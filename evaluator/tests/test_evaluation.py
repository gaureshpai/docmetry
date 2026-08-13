import json

from docmetry.evaluators import evaluate
from docmetry.io import write_artifact
from docmetry.models import DocumentArtifact, Line, MediaInfo, Page, ParserInfo


def test_extraction_stage_scores_required_spans(tmp_path):
    dataset = tmp_path / "dataset"
    truth = dataset / "ground_truth" / "extraction"
    truth.mkdir(parents=True)
    (truth / "case.json").write_text(
        json.dumps(
            {
                "id": "rfi",
                "document": "rfi_067",
                "page": 1,
                "expected": {"must_contain": ["saturated clays", "Building C"]},
            }
        )
    )
    inputs = tmp_path / "inputs"
    write_artifact(
        DocumentArtifact(
            document_id="rfi_067",
            parser=ParserInfo(name="fixture", version="1"),
            media=MediaInfo(kind="pdf", pages=1),
            pages=[
                Page(
                    number=1,
                    lines=[Line(index=0, text="Saturated clays at Building C")],
                )
            ],
        ),
        inputs / "rfi_067.json",
    )
    result = evaluate("extraction", dataset, inputs)
    assert result.passed
    assert result.score >= 0.8


def test_empty_stage_is_skipped_not_a_passing_score(tmp_path):
    result = evaluate("extraction", tmp_path / "dataset", tmp_path / "inputs")
    assert result.status == "SKIPPED"
    assert result.score == 0
    assert not result.passed
