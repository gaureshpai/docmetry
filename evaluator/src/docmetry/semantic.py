"""Optional final semantic answer judge boundary."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, Field, field_validator


class SemanticJudge(Protocol):
    def generate_questions(
        self, *, pdf: bytes, artifact_text: str, count: int
    ) -> list[GeneratedQuestion]: ...

    def answer_from_artifact(self, *, question: str, artifact_text: str) -> str: ...

    def judge(
        self, *, question: str, expected: str, evidence: list[str], candidate: str
    ) -> dict[str, int]: ...


class GeneratedQuestion(BaseModel):
    """A runtime-only question and PDF-grounded reference answer."""

    id: str
    question: str
    answerable: bool = True
    expected_answer: str
    required_evidence: list[str] = Field(default_factory=list)
    source_pages: list[int] = Field(default_factory=list)

    @field_validator("id", "question", "expected_answer", mode="before")
    @classmethod
    def normalize_text(cls, value: object) -> str:
        return "" if value is None else str(value)

    @field_validator("required_evidence", mode="before")
    @classmethod
    def normalize_evidence(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return [value]
        return (
            [str(item) for item in value] if isinstance(value, list) else [str(value)]
        )

    @field_validator("source_pages", mode="before")
    @classmethod
    def normalize_pages(cls, value: object) -> list[int]:
        if value is None:
            return []
        if isinstance(value, int):
            return [value]
        return (
            [int(item) for item in value] if isinstance(value, list) else [int(value)]
        )


def _json_payload(value: str) -> object:
    """Parse JSON returned by a model, tolerating a fenced response."""
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", value.strip())
    return json.loads(cleaned)


class GeminiJudge:
    """Optional Google GenAI implementation for final answer scoring only."""

    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        import os

        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError(
                "install docmetry[gemini] to use the Gemini judge"
            ) from exc
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is required for semantic judging")
        self._client = genai.Client(api_key=key)
        self._model = model or os.getenv("DOCMETRY_GEMINI_MODEL", "gemini-2.5-flash")

    def _generate(self, contents: object) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config={"response_mime_type": "application/json"},
        )
        return response.text

    def generate_questions(
        self, *, pdf: bytes, artifact_text: str, count: int
    ) -> list[GeneratedQuestion]:
        """Generate questions and references from the PDF, using extraction as context."""
        from google.genai import types

        prompt = (
            "Create a JSON array of exactly the requested number of document questions. "
            "Use the PDF as the source of truth and compare it with the extracted text. "
            "Include a mix of answerable and unanswerable questions. For answerable "
            "questions, provide a concise reference answer, required evidence phrases, "
            "and one-based source pages. For unanswerable questions set answerable false, "
            "expected_answer to an empty string, and explain the missing evidence in "
            "required_evidence. Never invent facts. Each object must contain id, question, "
            "answerable, expected_answer, required_evidence, source_pages.\n\n"
            f"Requested count: {count}\nExtracted artifact text:\n{artifact_text[:120000]}"
        )
        contents = [
            types.Part.from_bytes(data=pdf, mime_type="application/pdf"),
            prompt,
        ]
        payload = _json_payload(self._generate(contents))
        if not isinstance(payload, list):
            raise RuntimeError("Gemini question generation did not return a JSON array")
        questions = [GeneratedQuestion.model_validate(item) for item in payload]
        if len(questions) != count:
            raise RuntimeError(
                f"Gemini returned {len(questions)} questions; expected {count}"
            )
        return questions

    def answer_from_artifact(self, *, question: str, artifact_text: str) -> str:
        """Answer a generated question using only the extracted artifact."""
        prompt = (
            "Answer the question using only the extracted document text below. "
            "If the text does not support an answer, say that it is not answerable. "
            "Return JSON with an `answer` string and `evidence` array.\n\n"
            f"Question: {question}\nExtracted text:\n{artifact_text[:120000]}"
        )
        payload = _json_payload(self._generate(prompt))
        if not isinstance(payload, dict) or not isinstance(payload.get("answer"), str):
            raise RuntimeError("Gemini answer generation returned an invalid payload")
        return payload["answer"]

    def judge(
        self, *, question: str, expected: str, evidence: list[str], candidate: str
    ) -> dict[str, int]:
        prompt = (
            "Score the candidate answer against the committed reference. Return JSON only with "
            "integer scores from 0 to 4 for correctness, completeness, grounding, "
            "contradiction_handling, and citation_quality. Do not invent facts.\n\n"
            f"Question: {question}\nReference answer: {expected}\n"
            f"Evidence: {evidence}\nCandidate answer: {candidate}"
        )
        payload = _json_payload(self._generate(prompt))
        dimensions = (
            "correctness",
            "completeness",
            "grounding",
            "contradiction_handling",
            "citation_quality",
        )
        return {
            dimension: max(0, min(4, int(payload[dimension])))
            for dimension in dimensions
        }


class _TextSemanticJudge:
    """Shared text-only adapter behavior for hosted semantic judges."""

    def generate_questions(
        self, *, pdf: bytes, artifact_text: str, count: int
    ) -> list[GeneratedQuestion]:
        del pdf
        prompt = (
            "Create a JSON array of exactly the requested number of document questions. "
            "Use only the extracted document text as the source of truth. Include a mix "
            "of answerable and unanswerable questions. For answerable questions, provide "
            "a concise reference answer, required evidence phrases, and source pages when "
            "available. For unanswerable questions set answerable false and expected_answer "
            "to an empty string. Never invent facts. Each object must contain id, question, "
            "answerable, expected_answer, required_evidence, source_pages.\n\n"
            f"Requested count: {count}\nExtracted artifact text:\n{artifact_text[:120000]}"
        )
        payload = _json_payload(self._generate(prompt))
        if not isinstance(payload, list):
            raise RuntimeError("semantic provider did not return a JSON array")
        questions = [GeneratedQuestion.model_validate(item) for item in payload]
        if len(questions) != count:
            raise RuntimeError(
                f"semantic provider returned {len(questions)} questions; expected {count}"
            )
        return questions

    def answer_from_artifact(self, *, question: str, artifact_text: str) -> str:
        prompt = (
            "Answer the question using only the extracted document text below. If the "
            "text does not support an answer, say that it is not answerable. Return JSON "
            "with an `answer` string and `evidence` array.\n\n"
            f"Question: {question}\nExtracted text:\n{artifact_text[:120000]}"
        )
        payload = _json_payload(self._generate(prompt))
        if not isinstance(payload, dict) or not isinstance(payload.get("answer"), str):
            raise RuntimeError("semantic provider returned an invalid answer payload")
        return payload["answer"]

    def judge(
        self, *, question: str, expected: str, evidence: list[str], candidate: str
    ) -> dict[str, int]:
        prompt = (
            "Score the candidate answer against the committed reference. Return JSON only "
            "with integer scores from 0 to 4 for correctness, completeness, grounding, "
            "contradiction_handling, and citation_quality. Do not invent facts.\n\n"
            f"Question: {question}\nReference answer: {expected}\n"
            f"Evidence: {evidence}\nCandidate answer: {candidate}"
        )
        payload = _json_payload(self._generate(prompt))
        dimensions = (
            "correctness",
            "completeness",
            "grounding",
            "contradiction_handling",
            "citation_quality",
        )
        if not isinstance(payload, dict):
            raise RuntimeError("semantic provider returned an invalid score payload")
        return {
            dimension: max(0, min(4, int(payload[dimension])))
            for dimension in dimensions
        }


class OpenAIJudge(_TextSemanticJudge):
    """Optional OpenAI GPT adapter for text-only semantic evaluation."""

    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        import os

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "install docmetry[openai] to use the GPT adapter"
            ) from exc
        key = api_key or os.getenv("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is required for GPT semantic judging")
        self._client = OpenAI(api_key=key)
        self._model = model or os.getenv("DOCMETRY_OPENAI_MODEL", "gpt-4.1-mini")

    def _generate(self, prompt: str) -> str:
        response = self._client.responses.create(
            model=self._model,
            input=prompt,
            text={"format": {"type": "json_object"}},
        )
        return response.output_text


class AnthropicJudge(_TextSemanticJudge):
    """Optional Anthropic Claude adapter for text-only semantic evaluation."""

    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        import os

        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "install docmetry[anthropic] to use the Claude adapter"
            ) from exc
        key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is required for Claude semantic judging"
            )
        self._client = Anthropic(api_key=key)
        self._model = model or os.getenv(
            "DOCMETRY_ANTHROPIC_MODEL", "claude-sonnet-4-20250514"
        )

    def _generate(self, prompt: str) -> str:
        response = self._client.messages.create(
            model=self._model,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text if response.content else ""
        return text


def get_semantic_judge(provider: str, model: str | None = None) -> SemanticJudge:
    """Build an explicitly selected optional semantic provider."""
    normalized = provider.strip().lower()
    if normalized in {"gemini", "google"}:
        return GeminiJudge(model=model)
    if normalized in {"openai", "gpt"}:
        return OpenAIJudge(model=model)
    if normalized in {"anthropic", "claude"}:
        return AnthropicJudge(model=model)
    raise ValueError("semantic provider must be gemini, openai, or anthropic")


def judge_answer(
    judge: SemanticJudge,
    *,
    question: str,
    expected: str,
    evidence: list[str],
    candidate: str,
) -> dict[str, int]:
    """Delegate only final answer scoring to an injected semantic adapter."""
    return judge.judge(
        question=question, expected=expected, evidence=evidence, candidate=candidate
    )


def write_questions(questions: list[GeneratedQuestion], output: Path) -> None:
    """Write runtime-generated questions as ignored JSONL."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(question.model_dump_json() + "\n" for question in questions),
        encoding="utf-8",
    )


def read_questions(path: Path) -> list[GeneratedQuestion]:
    return [
        GeneratedQuestion.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def evaluate_generated_questions(
    *,
    judge: SemanticJudge,
    questions: list[GeneratedQuestion],
    artifact_text: str,
) -> list[dict[str, object]]:
    """Answer and judge generated questions against their PDF-grounded references."""
    results: list[dict[str, object]] = []
    for question in questions:
        candidate = judge.answer_from_artifact(
            question=question.question, artifact_text=artifact_text
        )
        scores = judge.judge(
            question=question.question,
            expected=question.expected_answer
            if question.answerable
            else "not answerable from the source",
            evidence=question.required_evidence,
            candidate=candidate,
        )
        results.append(
            {
                "id": question.id,
                "question": question.question,
                "candidate_answer": candidate,
                "expected_answer": question.expected_answer,
                "source_pages": question.source_pages,
                "scores": scores,
                "score": sum(scores.values()) / (4 * len(scores)),
            }
        )
    return results
