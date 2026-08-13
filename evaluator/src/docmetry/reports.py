"""Run summaries and baseline comparisons."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .evaluators import EvaluationResult


def write_report(results: list[EvaluationResult], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    payload = [asdict(result) for result in results]
    (output / "summary.json").write_text(json.dumps(payload, indent=2) + "\n")
    lines = [
        "# Evaluation report",
        "",
        "| Stage | Score | Status | Cases |",
        "| --- | ---: | --- | ---: |",
    ]
    for result in results:
        status = result.status
        lines.append(
            f"| {result.stage} | {result.score:.1%} | {status} | {result.cases} |"
        )
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def compare_reports(baseline: Path, current: Path) -> list[dict[str, object]]:
    """Compare stage scores from two summary files."""
    before = {
        item["stage"]: item["score"]
        for item in json.loads((baseline / "summary.json").read_text())
    }
    after = {
        item["stage"]: item["score"]
        for item in json.loads((current / "summary.json").read_text())
    }
    return [
        {
            "stage": stage,
            "baseline": before.get(stage),
            "current": score,
            "delta": score - before[stage],
        }
        for stage, score in after.items()
        if stage in before
    ]
