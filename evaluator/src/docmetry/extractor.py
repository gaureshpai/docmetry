"""Local PDF extraction into the evaluator's versioned artifact contract."""

from __future__ import annotations

import io
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Protocol, cast

from .models import (
    Block,
    DocumentArtifact,
    ExtractionOptions,
    Line,
    MediaInfo,
    Page,
    ParserInfo,
    Table,
    TableCell,
)
from .providers import extract_with_provider


class VisionTranscriber(Protocol):
    """Optional page transcriber used only after native/OCR extraction."""

    def transcribe(self, png: bytes, *, page_number: int) -> Page: ...


def _package_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "unknown"


def _bbox(value: object, height: float) -> list[float] | None:
    if value is None:
        return None
    box = value.to_top_left_origin(height)
    return [float(box.l), float(box.t), float(box.r), float(box.b)]


def _block_type(label: object) -> str:
    name = str(getattr(label, "value", label))
    return {
        "title": "title",
        "section_header": "title",
        "page_header": "header",
        "page_footer": "footer",
        "table": "table",
        "picture": "figure",
        "chart": "figure",
    }.get(name, "paragraph")


def _overlap(first: list[float], second: list[float]) -> float:
    width = min(first[2], second[2]) - max(first[0], second[0])
    height = min(first[3], second[3]) - max(first[1], second[1])
    if width <= 0 or height <= 0:
        return 0.0
    area = max(0.0, (first[2] - first[0]) * (first[3] - first[1]))
    return width * height / area if area else 0.0


def _pages_from_result(result: object, *, source: str) -> list[Page]:
    """Map a Docling result without importing Docling until extraction runs."""
    from docling_core.types.doc import ContentLayer, DocItem, TableItem

    document = result.document  # type: ignore[attr-defined]
    layers = {ContentLayer.BODY, ContentLayer.FURNITURE}
    seeds: dict[int, list[tuple[str, list[float] | None, object]]] = {}
    for item, _ in document.iterate_items(included_content_layers=layers):
        if not isinstance(item, DocItem):
            continue
        for provenance in item.prov:
            size = document.pages[provenance.page_no].size
            seeds.setdefault(provenance.page_no, []).append(
                (_block_type(item.label), _bbox(provenance.bbox, size.height), item)
            )

    output: list[Page] = []
    for converted_page in result.pages:  # type: ignore[attr-defined]
        page_number = converted_page.page_no
        width = float(converted_page.size.width)
        height = float(converted_page.size.height)
        parsed = converted_page.parsed_page
        blocks: list[Block] = []
        tables: list[Table] = []
        for block_id, (kind, box, item) in enumerate(seeds.get(page_number, [])):
            blocks.append(Block(id=block_id, type=cast(object, kind), bbox=box))
            if isinstance(item, TableItem):
                cells = [
                    TableCell(
                        row=cell.start_row_offset_idx,
                        column=cell.start_col_offset_idx,
                        text=cell.text,
                        bbox=_bbox(cell.bbox, height),
                        row_span=cell.row_span,
                        column_span=cell.col_span,
                    )
                    for cell in item.data.table_cells
                ]
                tables.append(
                    Table(
                        block=block_id,
                        rows=item.data.num_rows,
                        columns=item.data.num_cols,
                        cells=cells,
                    )
                )

        grouped: dict[int | None, list[tuple[list[float], str]]] = {}
        cells = sorted(parsed.textline_cells, key=lambda cell: cell.index)
        for cell in cells:
            text = cell.text.strip()
            if not text:
                continue
            box = _bbox(cell.rect.to_bounding_box(), height) or [0, 0, 0, 0]
            best_id: int | None = None
            best_score = 0.0
            for block in blocks:
                if block.bbox is not None:
                    score = _overlap(box, block.bbox)
                    if score > best_score:
                        best_id, best_score = block.id, score
            grouped.setdefault(best_id if best_score >= 0.2 else None, []).append(
                (box, text)
            )

        lines: list[Line] = []
        ordered = [block.id for block in blocks if block.id in grouped]
        if None in grouped:
            ordered.append(None)  # type: ignore[arg-type]
        for block_id in ordered:
            for box, text in sorted(
                grouped[block_id], key=lambda item: (item[0][1], item[0][0])
            ):
                index = len(lines)
                lines.append(Line(index=index, text=text, bbox=box, block=block_id))
                if block_id is not None:
                    blocks[block_id].lines.append(index)
        output.append(
            Page(
                number=page_number,
                width=width,
                height=height,
                rotation=int(parsed.dimension.angle),
                source=cast(object, source),
                lines=lines,
                blocks=blocks,
                tables=tables,
            )
        )
    return output


def _converter(*, ocr: bool) -> object:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, RapidOcrOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    options = PdfPipelineOptions(
        do_ocr=ocr,
        do_table_structure=True,
        generate_parsed_pages=True,
    )
    if ocr:
        options.ocr_options = RapidOcrOptions(force_full_page_ocr=True)
    return DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)}
    )


def _parse_pdf(
    content: bytes, document_id: str, *, ocr: bool, pages: list[int] | None
) -> list[Page]:
    from docling.datamodel.base_models import DocumentStream

    stream = DocumentStream(name=f"{document_id}.pdf", stream=io.BytesIO(content))
    kwargs = {} if pages is None else {"page_range": (min(pages), max(pages))}
    result = _converter(ocr=ocr).convert(stream, **kwargs)
    return _pages_from_result(result, source="ocr" if ocr else "native")


def extract_pdf(
    input_path: Path,
    *,
    document_id: str | None = None,
    options: ExtractionOptions | None = None,
    vision: VisionTranscriber | None = None,
) -> DocumentArtifact:
    """Extract a PDF into a standalone artifact with optional fallback tiers."""
    options = options or ExtractionOptions()
    content = input_path.read_bytes()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > options.max_file_mb:
        raise ValueError(f"file exceeds max_file_mb={options.max_file_mb}")

    identifier = document_id or input_path.stem
    native_pages = _parse_pdf(content, identifier, ocr=False, pages=None)
    if len(native_pages) > options.max_pages:
        raise ValueError(f"PDF exceeds max_pages={options.max_pages}")
    pages_by_number = {page.number: page for page in native_pages}

    ocr_pages = sorted(set(options.ocr_pages))
    if ocr_pages:
        for page in _parse_pdf(content, identifier, ocr=True, pages=ocr_pages):
            pages_by_number[page.number] = page
    if vision is not None:
        for page_number in sorted(set(options.vision_pages)):
            page = pages_by_number.get(page_number)
            if page is None or page.width is None or page.height is None:
                continue
            page_png = _render_page(content, page_number)
            pages_by_number[page_number] = vision.transcribe(
                page_png, page_number=page_number
            )

    pages = [pages_by_number[number] for number in sorted(pages_by_number)]
    return DocumentArtifact(
        document_id=identifier,
        parser=ParserInfo(
            name="docling",
            version=f"{_package_version('docling')}+docmetry-0.1",
        ),
        media=MediaInfo(kind="pdf", pages=len(pages)),
        pages=pages,
    )


def extract(
    input_path: Path,
    *,
    provider: str = "docling",
    document_id: str | None = None,
    options: ExtractionOptions | None = None,
) -> DocumentArtifact:
    """Extract one PDF through a named provider into the common contract."""
    return extract_with_provider(
        input_path, provider=provider, document_id=document_id, options=options
    )


def _render_page(content: bytes, page_number: int) -> bytes:
    """Render a bounded PNG for an injected vision transcriber."""
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(content)
    try:
        page = pdf[page_number - 1]
        width, height = page.get_size()
        scale = min(150 / 72, 1568 / max(width, height, 1))
        image = page.render(scale=scale).to_pil()
    finally:
        pdf.close()
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
