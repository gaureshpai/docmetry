from pathlib import Path

from docmetry.io import write_bundle
from docmetry.models import DocumentArtifact, Line, MediaInfo, Page, ParserInfo
from docmetry.providers import ProviderError, get_provider, list_providers
from docmetry.semantic import GeneratedQuestion, read_questions, write_questions


def test_provider_registry_is_lazy_and_explicit():
    assert "pypdf" in list_providers()
    assert get_provider("pdf-inspector").name == "pdf-inspector"
    try:
        get_provider("not-a-provider")
    except ProviderError as error:
        assert "choose one of" in str(error)
    else:
        raise AssertionError("unknown provider should fail")


def test_bundle_contains_artifact_chunks_text_and_manifest(tmp_path: Path):
    source = tmp_path / "sample.pdf"
    source.write_bytes(b"fixture")
    artifact = DocumentArtifact(
        document_id="sample",
        parser=ParserInfo(name="fixture", version="1"),
        media=MediaInfo(kind="pdf", pages=1),
        pages=[Page(number=1, lines=[Line(index=0, text="hello")])],
    )
    bundle = write_bundle(artifact, tmp_path / "outputs", input_path=source, options={})
    assert (bundle / "artifact.json").exists()
    assert (bundle / "chunks.jsonl").read_text().strip()
    assert (bundle / "canonical.txt").read_text() == "hello"
    assert '"sha256"' in (bundle / "manifest.json").read_text()


def test_generated_questions_are_runtime_jsonl(tmp_path: Path):
    path = tmp_path / "questions.jsonl"
    write_questions(
        [
            GeneratedQuestion(
                id="q1",
                question="What is stated?",
                expected_answer="A fact",
                source_pages=[1],
            )
        ],
        path,
    )
    loaded = read_questions(path)
    assert loaded[0].source_pages == [1]


def test_generated_question_normalizes_single_evidence_and_page():
    question = GeneratedQuestion.model_validate(
        {
            "id": "q1",
            "question": "What happened?",
            "expected_answer": "A fact",
            "required_evidence": "A supporting phrase",
            "source_pages": 2,
        }
    )
    assert question.required_evidence == ["A supporting phrase"]
    assert question.source_pages == [2]
