"""Layout-aware, line-anchored chunk generation."""

from __future__ import annotations

from pydantic import BaseModel, Field

from .models import DocumentArtifact, Page

TARGET_CHARS = 1500
HARD_MAX_CHARS = 3000


class Chunk(BaseModel):
    index: int
    text: str
    page_start: int
    page_end: int
    line_start: int
    line_end: int
    char_start: int
    char_end: int
    section_path: str = ""
    chunk_kind: str = "text"
    line_map: list[dict[str, object]] = Field(default_factory=list)


def canonical_text(artifact: DocumentArtifact) -> str:
    """Return the stable text surface used by chunk character offsets."""
    return "\n\n".join(
        "\n".join(line.text for line in page.lines) for page in artifact.pages
    )


def chunk_artifact(
    artifact: DocumentArtifact, target_chars: int = TARGET_CHARS
) -> list[Chunk]:
    """Pack lines without crossing pages or splitting a line."""
    chunks: list[Chunk] = []
    absolute = 0
    index = 0
    for page in artifact.pages:
        pending: list[tuple[int, str, int]] = []
        page_start = absolute
        for line in page.lines:
            proposed = (
                sum(len(item[1]) for item in pending) + len(pending) + len(line.text)
            )
            if pending and proposed > min(target_chars, HARD_MAX_CHARS):
                chunks.append(_make_chunk(index, page, pending, page_start))
                index += 1
                pending = []
            pending.append((line.index, line.text, absolute))
            absolute += len(line.text) + 1
        if pending:
            chunks.append(_make_chunk(index, page, pending, page_start))
            index += 1
        absolute = (
            page_start
            + sum(len(line.text) for line in page.lines)
            + max(len(page.lines) - 1, 0)
            + 2
        )
    return chunks


def _make_chunk(
    index: int, page: Page, lines: list[tuple[int, str, int]], page_start: int
) -> Chunk:
    text = "\n".join(item[1] for item in lines)
    start = lines[0][2]
    return Chunk(
        index=index,
        text=text,
        page_start=page.number,
        page_end=page.number,
        line_start=lines[0][0],
        line_end=lines[-1][0],
        char_start=start,
        char_end=start + len(text),
        line_map=[
            {
                "page": page.number,
                "line": line_no,
                "char_start": rel,
                "char_end": rel + len(value),
                "bbox": next(
                    (line.bbox for line in page.lines if line.index == line_no), None
                ),
            }
            for rel, (line_no, value, _) in _relative(lines)
        ],
    )


def _relative(
    lines: list[tuple[int, str, int]],
) -> list[tuple[int, tuple[int, str, int]]]:
    output: list[tuple[int, tuple[int, str, int]]] = []
    position = 0
    for line in lines:
        output.append((position, line))
        position += len(line[1]) + 1
    return output
