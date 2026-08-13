#!/usr/bin/env python3
"""Run an independent PDF-provider benchmark and optionally judge answers."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import traceback
import re
from datetime import UTC, datetime
from pathlib import Path


DEFAULT_PROVIDERS = (
    "docling",
    "pypdf",
    "pdfplumber",
    "pdfminer",
    "pdf-inspector",
    "firecrawl",
)


def load_dotenv(path: Path) -> None:
    """Load simple KEY=VALUE entries without printing secrets."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def pdfs(corpus: Path) -> list[Path]:
    """Return PDFs in stable order, including PDFs in corpus subdirectories."""
    return sorted(
        path
        for path in corpus.rglob("*")
        if path.is_file() and path.suffix.lower() == ".pdf"
    )


def question_file(questions: Path, document: Path) -> Path:
    """Find the generated question file matching a PDF stem."""
    return questions / f"{document.stem}.questions.jsonl"


def run_extraction(
    *, corpus: Path, output: Path, providers: list[str], max_file_mb: int
) -> list[dict[str, object]]:
    """Extract every PDF with every provider and persist one status per pair."""
    from docmetry.io import write_bundle
    from docmetry.models import ExtractionOptions
    from docmetry.providers import extract_with_provider

    statuses: list[dict[str, object]] = []
    options = ExtractionOptions(max_file_mb=max_file_mb)
    documents = pdfs(corpus)
    if not documents:
        raise SystemExit(f"No PDFs found under {corpus}")
    for provider in providers:
        for document in documents:
            started = datetime.now(UTC)
            existing_bundle = output / "providers" / provider / document.stem
            record: dict[str, object] = {
                "provider": provider,
                "document": document.name,
                "document_id": document.stem,
            }
            if (existing_bundle / "artifact.json").exists():
                artifact_payload = json.loads(
                    (existing_bundle / "artifact.json").read_text(encoding="utf-8")
                )
                record.update(
                    {
                        "status": "cached",
                        "bundle": str(existing_bundle.relative_to(output)),
                        "pages": len(artifact_payload.get("pages", [])),
                        "characters": len(
                            (existing_bundle / "canonical.txt").read_text(
                                encoding="utf-8"
                            )
                        ),
                        "chunks": sum(
                            1
                            for line in (existing_bundle / "chunks.jsonl")
                            .read_text(encoding="utf-8")
                            .splitlines()
                            if line
                        ),
                    }
                )
                record["duration_seconds"] = 0.0
                statuses.append(record)
                print(f"extract {provider:13} {document.name[:58]:58} cached")
                continue
            try:
                artifact = extract_with_provider(
                    document, provider=provider, options=options
                )
                bundle = write_bundle(
                    artifact,
                    output / "providers" / provider,
                    input_path=document,
                    options=options,
                )
                canonical = bundle / "canonical.txt"
                chunks = bundle / "chunks.jsonl"
                record.update(
                    {
                        "status": "ok",
                        "bundle": str(bundle.relative_to(output)),
                        "pages": len(artifact.pages),
                        "characters": len(canonical.read_text(encoding="utf-8")),
                        "chunks": sum(
                            1 for line in chunks.read_text().splitlines() if line
                        ),
                    }
                )
            except (
                Exception
            ) as error:  # keep the matrix running after one provider fails
                record.update(
                    {
                        "status": "error",
                        "error": f"{type(error).__name__}: {error}",
                        "traceback": traceback.format_exc(limit=3),
                    }
                )
            record["duration_seconds"] = (datetime.now(UTC) - started).total_seconds()
            statuses.append(record)
            print(f"extract {provider:13} {document.name[:58]:58} {record['status']}")
    return statuses


def copy_questions(source: Path | None, output: Path, documents: list[Path]) -> int:
    """Copy one immutable shared question set per PDF into the ignored run."""
    if source is None:
        return 0
    destination = output / "questions"
    destination.mkdir(parents=True, exist_ok=True)
    copied = 0
    for document in documents:
        source_file = question_file(source, document)
        if not source_file.exists():
            continue
        shutil.copy2(source_file, destination / source_file.name)
        copied += 1
    return copied


def run_semantic(
    *,
    output: Path,
    providers: list[str],
    documents: list[Path],
    judge_provider: str,
    model: str | None,
) -> list[dict[str, object]]:
    """Evaluate identical generated questions with one semantic adapter."""
    from docmetry.semantic import (
        evaluate_generated_questions,
        get_semantic_judge,
        read_questions,
    )

    judge = get_semantic_judge(judge_provider, model=model)
    results: list[dict[str, object]] = []
    for provider in providers:
        for document in documents:
            bundle = output / "providers" / provider / document.stem
            questions_path = output / "questions" / f"{document.stem}.questions.jsonl"
            record: dict[str, object] = {
                "provider": provider,
                "document": document.name,
                "judge_provider": judge_provider,
            }
            if not (bundle / "canonical.txt").exists() or not questions_path.exists():
                record.update(
                    {"status": "skipped", "reason": "missing extraction or questions"}
                )
                results.append(record)
                continue
            try:
                evaluated = evaluate_generated_questions(
                    judge=judge,
                    questions=read_questions(questions_path),
                    artifact_text=(bundle / "canonical.txt").read_text(
                        encoding="utf-8"
                    ),
                )
                result_path = (
                    output
                    / "evaluations"
                    / judge_provider
                    / provider
                    / f"{document.stem}.results.jsonl"
                )
                result_path.parent.mkdir(parents=True, exist_ok=True)
                result_path.write_text(
                    "".join(
                        json.dumps(item, ensure_ascii=False) + "\n"
                        for item in evaluated
                    ),
                    encoding="utf-8",
                )
                scores = [float(item["score"]) for item in evaluated]
                record.update(
                    {
                        "status": "ok",
                        "questions": len(evaluated),
                        "mean_score": sum(scores) / len(scores) if scores else 0.0,
                        "results": str(result_path.relative_to(output)),
                    }
                )
            except Exception as error:
                record.update(
                    {"status": "error", "error": f"{type(error).__name__}: {error}"}
                )
            results.append(record)
            print(
                f"eval    {judge_provider:10} {provider:13} "
                f"{document.name[:48]:48} {record['status']}"
            )
    return results


def normalized(value: str) -> str:
    """Normalize text for deterministic evidence comparisons."""
    return re.sub(r"\s+", " ", value.casefold().replace("\u00a0", " ")).strip()


def run_deterministic(
    *, output: Path, providers: list[str], documents: list[Path]
) -> list[dict[str, object]]:
    """Score artifact preservation without an LLM or network dependency."""
    from docmetry.semantic import read_questions

    results: list[dict[str, object]] = []
    for provider in providers:
        for document in documents:
            bundle = output / "providers" / provider / document.stem
            questions_path = output / "questions" / f"{document.stem}.questions.jsonl"
            record: dict[str, object] = {
                "provider": provider,
                "document": document.name,
            }
            try:
                text = normalized(
                    (bundle / "canonical.txt").read_text(encoding="utf-8")
                )
                questions = (
                    read_questions(questions_path) if questions_path.exists() else []
                )
                evidence = [
                    phrase
                    for question in questions
                    for phrase in question.required_evidence
                    if phrase
                ]
                evidence_hits = sum(normalized(phrase) in text for phrase in evidence)
                answer_tokens = [
                    token
                    for question in questions
                    if question.answerable
                    for token in re.findall(
                        r"[\w$-]+", normalized(question.expected_answer)
                    )
                    if len(token) > 1
                ]
                answer_hits = sum(token in text for token in answer_tokens)
                source_pages = {
                    page for question in questions for page in question.source_pages
                }
                artifact = json.loads(
                    (bundle / "artifact.json").read_text(encoding="utf-8")
                )
                available_pages = {page["number"] for page in artifact.get("pages", [])}
                chunks_file = bundle / "chunks.jsonl"
                chunks = [
                    json.loads(line)
                    for line in chunks_file.read_text(encoding="utf-8").splitlines()
                    if line
                ]
                record.update(
                    {
                        "status": "ok" if questions else "artifact_only",
                        "artifact_integrity": 1.0,
                        "questions": len(questions),
                        "evidence_phrases": len(evidence),
                        "evidence_recall": evidence_hits / len(evidence)
                        if evidence
                        else 1.0,
                        "answer_tokens": len(answer_tokens),
                        "answer_token_recall": answer_hits / len(answer_tokens)
                        if answer_tokens
                        else 1.0,
                        "source_page_coverage": len(source_pages & available_pages)
                        / len(source_pages)
                        if source_pages
                        else 1.0,
                        "characters": len(text),
                        "chunks_with_provenance": sum(
                            bool(chunk.get("provenance")) for chunk in chunks
                        ),
                    }
                )
            except Exception as error:
                record.update(
                    {"status": "error", "error": f"{type(error).__name__}: {error}"}
                )
            results.append(record)
    path = output / "deterministic" / "results.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in results),
        encoding="utf-8",
    )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("runs/provider-benchmark"))
    parser.add_argument(
        "--questions",
        type=Path,
        default=None,
        help="Optional directory of authored/generated question JSONL files",
    )
    parser.add_argument("--provider", action="append", dest="providers")
    parser.add_argument("--max-file-mb", type=int, default=100)
    parser.add_argument(
        "--evaluate", action="store_true", help="Run semantic answer evaluation"
    )
    parser.add_argument(
        "--judge-provider",
        default="gemini",
        choices=("gemini", "openai", "anthropic"),
        help="Semantic adapter used with --evaluate",
    )
    parser.add_argument(
        "--gemini-model",
        "--judge-model",
        dest="judge_model",
        default=None,
    )
    parser.add_argument(
        "--dotenv", type=Path, default=Path("/root/brink-knowledge/.env")
    )
    args = parser.parse_args()

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluator" / "src"))
    load_dotenv(args.dotenv)
    providers = args.providers or list(DEFAULT_PROVIDERS)
    args.output.mkdir(parents=True, exist_ok=True)
    documents = pdfs(args.corpus)
    statuses = run_extraction(
        corpus=args.corpus,
        output=args.output,
        providers=providers,
        max_file_mb=args.max_file_mb,
    )
    copied = copy_questions(args.questions, args.output, documents)
    evaluation = (
        run_semantic(
            output=args.output,
            providers=providers,
            documents=documents,
            judge_provider=args.judge_provider,
            model=args.judge_model,
        )
        if args.evaluate
        else []
    )
    deterministic = run_deterministic(
        output=args.output, providers=providers, documents=documents
    )
    summary_path = args.output / "summary.json"
    previous: dict[str, object] = {}
    if summary_path.exists():
        previous = json.loads(summary_path.read_text(encoding="utf-8"))

    def merge_records(
        old: object, new: list[dict[str, object]], keys: tuple[str, ...]
    ) -> list[dict[str, object]]:
        """Make rerunning one provider preserve the rest of the matrix."""
        merged = (
            {
                tuple(str(record.get(key, "")) for key in keys): record
                for record in old
                if isinstance(record, dict)
            }
            if isinstance(old, list)
            else {}
        )
        merged.update(
            {tuple(str(record.get(key, "")) for key in keys): record for record in new}
        )
        return list(merged.values())

    summary = {
        "created_at": datetime.now(UTC).isoformat(),
        "corpus": str(args.corpus),
        "documents": len(documents),
        "providers": providers,
        "questions_copied": copied,
        "extractions": merge_records(
            previous.get("extractions", []), statuses, ("provider", "document")
        ),
        "evaluations": merge_records(
            previous.get("evaluations", []),
            evaluation,
            ("judge_provider", "provider", "document"),
        ),
        "deterministic": deterministic,
    }
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"saved benchmark to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
