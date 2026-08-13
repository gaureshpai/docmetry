"""Optional PDF Inspector adapter with a deliberately small normalization shim."""

from __future__ import annotations

import io

from .models import (
    DocumentArtifact,
    ExtractionOptions,
    Line,
    MediaInfo,
    Page,
    ParserInfo,
)


def extract_pdf_inspector(
    content: bytes, *, document_id: str, options: ExtractionOptions
) -> DocumentArtifact:
    import pdf_inspector
    from pypdf import PdfReader

    detected = pdf_inspector.detect_pdf_bytes(content)
    count = int(detected.page_count)
    if count > options.max_pages:
        raise ValueError(f"PDF has {count} pages, max is {options.max_pages}")
    reader = PdfReader(io.BytesIO(content))
    by_page: dict[int, list[object]] = {}
    for item in pdf_inspector.extract_text_with_positions_bytes(content):
        by_page.setdefault(int(getattr(item, "page", 0)), []).append(item)
    pages: list[Page] = []
    for number in range(1, count + 1):
        raw = reader.pages[number - 1]
        crop = raw.cropbox
        left = float(crop.left)
        width, height = float(crop.right - crop.left), float(crop.top - crop.bottom)
        items = sorted(
            by_page.get(number, []),
            key=lambda item: (
                -float(getattr(item, "y", 0)),
                float(getattr(item, "x", 0)),
            ),
        )
        lines = []
        for item in items:
            text = str(getattr(item, "text", "") or "").strip()
            if not text:
                continue
            x, y = float(getattr(item, "x", 0)) - left, float(getattr(item, "y", 0))
            item_width, item_height = (
                float(getattr(item, "width", 0)),
                float(getattr(item, "height", 0)),
            )
            lines.append(
                Line(
                    index=len(lines),
                    text=text,
                    bbox=[x, height - (y + item_height), x + item_width, height - y],
                )
            )
        pages.append(
            Page(
                number=number, width=width, height=height, source="native", lines=lines
            )
        )
    return DocumentArtifact(
        document_id=document_id,
        parser=ParserInfo(name="pdf-inspector", version="optional"),
        media=MediaInfo(kind="pdf", pages=count),
        pages=pages,
        metadata={"provider": "pdf-inspector"},
    )
