"""Optional Firecrawl AnyDoc adapter.

AnyDoc's Markdown is authoritative reading order. When AnyDoc rejects a
scanned PDF, the adapter uses the same local RapidOCR path as PDF Inspector.
"""

from __future__ import annotations

import io

from .models import (
    DocumentArtifact,
    Line,
    MediaInfo,
    Page,
    ParserInfo,
    ExtractionOptions,
)


def extract_firecrawl(
    content: bytes, *, document_id: str, options: ExtractionOptions, file_name: str
) -> DocumentArtifact:
    import anydoc
    from pypdf import PdfReader

    detected = anydoc.format_from_bytes(content) or "pdf"
    if detected.lower() != "pdf":
        raise ValueError(f"firecrawl provider expects PDF input, got {detected}")
    reader = PdfReader(io.BytesIO(content))
    count = len(reader.pages)
    if count > options.max_pages:
        raise ValueError(f"PDF has {count} pages, max is {options.max_pages}")
    # AnyDoc currently exposes document-level Markdown. Keep it as a single
    # provider-authored page so the text is preserved instead of falling back
    # to a different extractor. Page-level provenance is unavailable here.
    try:
        markdown = anydoc.to_markdown_bytes(content, "pdf")
        extraction_mode = "anydoc-markdown"
    except Exception as error:
        if options.ocr == "never":
            raise
        from .provider_ocr import ocr_pdf_pages

        pages = ocr_pdf_pages(
            content,
            options=options,
            page_numbers=options.ocr_pages if options.ocr == "pages" else None,
        )
        return DocumentArtifact(
            document_id=document_id,
            parser=ParserInfo(name="firecrawl-anydoc", version="optional"),
            media=MediaInfo(kind="pdf", pages=count),
            pages=pages,
            metadata={
                "provider": "firecrawl-anydoc",
                "file_name": file_name,
                "extraction_mode": "rapidocr-fallback",
                "upstream_error": f"{type(error).__name__}: {error}",
            },
        )
    pages = []
    for number in range(1, count + 1):
        raw = reader.pages[number - 1]
        crop = raw.cropbox
        lines = [
            Line(index=i, text=text.strip())
            for i, text in enumerate(
                (str(markdown) if number == 1 else "").splitlines()
            )
            if text.strip()
        ]
        pages.append(
            Page(
                number=number,
                width=float(crop.right - crop.left),
                height=float(crop.top - crop.bottom),
                source="native",
                lines=lines,
            )
        )
    return DocumentArtifact(
        document_id=document_id,
        parser=ParserInfo(name="firecrawl-anydoc", version="optional"),
        media=MediaInfo(kind="pdf", pages=count),
        pages=pages,
        metadata={
            "provider": "firecrawl-anydoc",
            "file_name": file_name,
            "extraction_mode": extraction_mode,
        },
    )
