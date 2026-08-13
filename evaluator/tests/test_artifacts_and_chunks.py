from docmetry.chunks import canonical_text, chunk_artifact
from docmetry.models import Block, DocumentArtifact, Line, MediaInfo, Page, ParserInfo


def artifact() -> DocumentArtifact:
    return DocumentArtifact(
        document_id="doc-1",
        parser=ParserInfo(name="fixture", version="1"),
        media=MediaInfo(kind="pdf", pages=2),
        pages=[
            Page(
                number=1,
                lines=[
                    Line(index=0, text="CO-007", block=0),
                    Line(index=1, text="$84,150", block=0),
                ],
                blocks=[Block(id=0, type="paragraph", lines=[0, 1])],
            ),
            Page(number=2, lines=[Line(index=0, text="Allowance I")]),
        ],
    )


def test_canonical_text_and_chunk_offsets():
    document = artifact()
    assert canonical_text(document) == "CO-007\n$84,150\n\nAllowance I"
    chunks = chunk_artifact(document, target_chars=100)
    assert chunks[0].text == "CO-007\n$84,150"
    assert (
        canonical_text(document)[chunks[0].char_start : chunks[0].char_end]
        == chunks[0].text
    )
    assert chunks[0].line_map[1]["line"] == 1


def test_chunker_does_not_cross_pages():
    chunks = chunk_artifact(artifact(), target_chars=10)
    assert all(chunk.page_start == chunk.page_end for chunk in chunks)
