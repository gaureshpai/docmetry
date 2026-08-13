"""Contract-level deterministic stage evaluators."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .io import read_artifacts
from .metrics import (
    normalize,
    recall_at,
    similarity,
    token_precision_recall,
)


@dataclass(frozen=True)
class EvaluationResult:
    stage: str
    score: float
    passed: bool
    cases: int
    failures: list[dict[str, object]]
    status: str = "PASS"


def evaluate_gemini(
    dataset: Path,
    input_directory: Path,
    provider: str = "gemini",
    model: str | None = None,
) -> EvaluationResult:
    """Judge candidate answers with one explicitly selected semantic adapter."""
    from .semantic import get_semantic_judge

    judge = get_semantic_judge(provider, model=model)
    cases = _cases(dataset, "answers")
    candidates: dict[str, dict[str, Any]] = {}
    for path in sorted(input_directory.rglob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                value = json.loads(line)
                candidates[str(value["id"])] = value
    scores: list[float] = []
    failures: list[dict[str, object]] = []
    for case in cases:
        candidate = candidates.get(str(case.get("id")))
        if candidate is None:
            scores.append(0.0)
            failures.append({"id": case.get("id"), "reason": "missing candidate"})
            continue
        result = judge.judge(
            question=str(case.get("question", "")),
            expected=str(case.get("expected_answer", "")),
            evidence=[str(item) for item in case.get("required_evidence", [])],
            candidate=str(candidate.get("answer", "")),
        )
        score = sum(result.values()) / (4 * len(result)) if result else 0.0
        scores.append(score)
        if score < float(case.get("threshold", 0.75)):
            failures.append(
                {"id": case.get("id"), "score": score, "dimensions": result}
            )
    score = sum(scores) / len(scores) if scores else 0.0
    status = "PASS" if cases and not failures else "FAIL" if failures else "SKIPPED"
    return EvaluationResult(
        f"gemini:{provider}", score, status == "PASS", len(cases), failures, status
    )


def _cases(dataset: Path, stage: str) -> list[dict[str, Any]]:
    directory = dataset / "ground_truth" / stage.replace("-", "_")
    output: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.json")) + sorted(directory.glob("*.yaml")):
        if path.suffix == ".json":
            output.append(json.loads(path.read_text(encoding="utf-8")))
        else:
            import yaml

            value = yaml.safe_load(path.read_text(encoding="utf-8"))
            output.extend(value if isinstance(value, list) else [value])
    return output


def evaluate(
    stage: str, dataset: Path, input_directory: Path, threshold: float = 0.0
) -> EvaluationResult:
    """Run one stage using its focused ground-truth cases."""
    cases = _cases(dataset, stage)
    artifacts = {
        artifact.document_id: artifact for artifact in read_artifacts(input_directory)
    }
    failures: list[dict[str, object]] = []
    scores: list[float] = []
    for case in cases:
        score = _score_case(stage, case, artifacts, input_directory)
        scores.append(score)
        if score < float(case.get("threshold", threshold)):
            failures.append({"id": case.get("id", "unknown"), "score": score})
    score = sum(scores) / len(scores) if scores else 0.0
    status = "FAIL" if failures else "SKIPPED" if not cases else "PASS"
    return EvaluationResult(
        stage,
        score,
        status == "PASS" and score >= threshold,
        len(cases),
        failures,
        status,
    )


def _score_case(
    stage: str, case: dict[str, Any], artifacts: dict[str, Any], input_directory: Path
) -> float:
    if stage in {"extraction", "ocr"}:
        artifact = artifacts.get(str(case.get("document")))
        if artifact is None:
            return 0.0
        page = next((p for p in artifact.pages if p.number == case.get("page")), None)
        actual = "\n".join(line.text for line in page.lines) if page else ""
        required = case.get("expected", {}).get("must_contain", [])
        forbidden = case.get("expected", {}).get("must_not_contain", [])
        if any(normalize(str(item)) not in normalize(actual) for item in required):
            return 0.0
        if any(normalize(str(item)) in normalize(actual) for item in forbidden):
            return 0.0
        expected = "\n".join(map(str, required))
        precision, recall = token_precision_recall(expected, actual)
        return (precision + recall) / 2 if expected else 1.0
    if stage == "retrieval":
        results = case.get("results", [])
        relevant = set(map(str, case.get("relevant", [])))
        return recall_at(
            (str(item.get("document_id")) for item in results), relevant, 5
        )
    if stage == "chunks":
        chunks = []
        for path in sorted(input_directory.rglob("chunks.jsonl")):
            chunks.extend(
                json.loads(line)
                for line in path.read_text().splitlines()
                if line.strip()
            )
        required = [normalize(str(item)) for item in case.get("same_chunk", [])]
        return (
            1.0
            if any(
                all(item in normalize(str(chunk.get("text", ""))) for item in required)
                for chunk in chunks
            )
            else 0.0
        )
    if stage == "visual_coverage":
        return _score_case("extraction", case, artifacts, input_directory)
    return _generic_case_score(case, input_directory)


def _generic_case_score(case: dict[str, Any], input_directory: Path) -> float:
    expected = case.get("expected")
    candidates = [
        input_directory / f"{case.get('id', '')}.json",
        *input_directory.rglob(f"{case.get('id', '')}.json"),
    ]
    actual_path = next((path for path in candidates if path.exists()), candidates[0])
    if not actual_path.exists():
        return 0.0
    actual = json.loads(actual_path.read_text(encoding="utf-8"))
    if isinstance(expected, dict) and isinstance(actual, dict):
        matches = sum(
            normalize(str(actual.get(key))) == normalize(str(value))
            for key, value in expected.items()
        )
        return matches / len(expected) if expected else 1.0
    return similarity(str(expected), str(actual))
