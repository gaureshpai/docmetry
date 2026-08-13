"""Typer CLI for extraction, evaluation, and regression reports."""

from __future__ import annotations

import json
import hashlib
from datetime import UTC, datetime
from pathlib import Path

import typer

from .evaluators import evaluate
from .extractor import extract as extract_document
from .io import write_bundle
from .models import ExtractionOptions
from .providers import list_providers
from .reports import compare_reports, write_report
from .semantic import (
    evaluate_generated_questions,
    get_semantic_judge,
    read_questions,
    write_questions,
)

app = typer.Typer(no_args_is_help=True)

STAGES = [
    "extraction",
    "ocr",
    "visual-coverage",
    "layout",
    "classification",
    "structured",
    "chunks",
    "provenance",
    "entities",
    "relationships",
    "temporal",
    "contradictions",
    "arithmetic",
    "retrieval",
    "answer",
    "gemini",
]


@app.command()
def extract(
    input: Path = typer.Option(..., exists=True, readable=True),
    output: Path = typer.Option(..., file_okay=False),
    document_id: str | None = typer.Option(None),
    provider: str = typer.Option(
        "docling",
        help="Provider: docling, pypdf, pdfplumber, pdfminer, pdf-inspector, firecrawl.",
    ),
    ocr: str = typer.Option("auto", help="OCR policy: auto, pages, always, or never."),
    ocr_page: list[int] = typer.Option(
        [], help="1-based page to re-run through local OCR."
    ),
):
    """Extract one PDF into a versioned JSON artifact."""
    if ocr not in {"auto", "pages", "always", "never"}:
        raise typer.BadParameter("ocr must be auto, pages, always, or never")
    options = ExtractionOptions(ocr_pages=ocr_page, ocr=ocr)
    artifact = extract_document(
        input, provider=provider, document_id=document_id, options=options
    )
    bundle = write_bundle(artifact, output, input_path=input, options=options)
    typer.echo(str(bundle))


@app.command("providers")
def providers() -> None:
    """List official extraction provider names."""
    for name in list_providers():
        typer.echo(name)


@app.command("generate-questions")
def generate_questions(
    input: Path = typer.Option(..., exists=True, readable=True),
    artifact: Path = typer.Option(..., exists=True, file_okay=False),
    output: Path = typer.Option(..., file_okay=True),
    count: int = typer.Option(10, min=1, max=100),
    judge_provider: str = typer.Option("gemini", help="gemini, openai, or anthropic"),
    judge_model: str | None = typer.Option(None, "--judge-model", "--gemini-model"),
):
    """Generate runtime-only questions from a PDF and its extracted artifact."""
    artifact_file = artifact / "artifact.json"
    canonical_file = artifact / "canonical.txt"
    if not artifact_file.exists() or not canonical_file.exists():
        raise typer.BadParameter("artifact must be an extraction bundle directory")
    questions = get_semantic_judge(
        judge_provider, model=judge_model
    ).generate_questions(
        pdf=input.read_bytes(), artifact_text=canonical_file.read_text(), count=count
    )
    write_questions(questions, output)
    typer.echo(str(output))


@app.command("evaluate-questions")
def evaluate_questions(
    input: Path = typer.Option(..., exists=True, readable=True),
    artifact: Path = typer.Option(..., exists=True, file_okay=False),
    questions: Path = typer.Option(..., exists=True, readable=True),
    output: Path = typer.Option(..., file_okay=True),
    judge_provider: str = typer.Option("gemini", help="gemini, openai, or anthropic"),
    judge_model: str | None = typer.Option(None, "--judge-model", "--gemini-model"),
):
    """Answer generated questions from extracted text and score them against PDF truth."""
    canonical_file = artifact / "canonical.txt"
    manifest_file = artifact / "manifest.json"
    if not canonical_file.exists() or not manifest_file.exists():
        raise typer.BadParameter("artifact must be an extraction bundle directory")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    expected_hash = str(manifest.get("input", {}).get("sha256", ""))
    actual_hash = hashlib.sha256(input.read_bytes()).hexdigest()
    if not expected_hash or expected_hash != actual_hash:
        raise typer.BadParameter(
            "the PDF does not match the input used to create the extraction artifact"
        )
    results = evaluate_generated_questions(
        judge=get_semantic_judge(judge_provider, model=judge_model),
        questions=read_questions(questions),
        artifact_text=canonical_file.read_text(),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "".join(
            json.dumps({**result, "pdf_sha256": actual_hash}) + "\n"
            for result in results
        ),
        encoding="utf-8",
    )
    typer.echo(str(output))


@app.command()
def run(
    stage: str | None = typer.Option(None),
    all_stages: bool = typer.Option(False, "--all"),
    dataset: Path = typer.Option(..., exists=True, file_okay=False),
    input: Path = typer.Option(..., exists=True, file_okay=False),
    output: Path = typer.Option(Path("runs"), file_okay=False),
    offline: bool = typer.Option(False),
    judge_provider: str = typer.Option("gemini", help="gemini, openai, or anthropic"),
    judge_model: str | None = typer.Option(None, "--judge-model", "--gemini-model"),
):
    """Run one stage or every deterministic stage."""
    if offline and stage == "gemini":
        raise typer.BadParameter("Gemini cannot run in offline mode")
    if all_stages == (stage is not None):
        raise typer.BadParameter("choose exactly one of --stage or --all")
    requested = (
        [name for name in STAGES if name != "gemini"] if all_stages else [stage or ""]
    )
    unknown = [name for name in requested if name not in STAGES]
    if unknown:
        raise typer.BadParameter(f"unknown stage: {unknown[0]}")
    from .evaluators import evaluate_gemini

    results = [
        evaluate_gemini(dataset, input, judge_provider, judge_model)
        if name == "gemini"
        else evaluate(name.replace("-", "_"), dataset, input)
        for name in requested
    ]
    run_dir = output / datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    write_report(results, run_dir)
    for result in results:
        typer.echo(f"{result.stage}: {result.score:.1%} {result.status}")
    raise typer.Exit(
        code=0
        if all(result.passed or result.status == "SKIPPED" for result in results)
        else 1
    )


@app.command()
def compare(baseline: Path, current: Path):
    """Print stage deltas between two report directories."""
    for item in compare_reports(baseline, current):
        typer.echo(
            f"{item['stage']}: {item['baseline']:.1%} -> {item['current']:.1%} ({item['delta']:+.1%})"
        )
