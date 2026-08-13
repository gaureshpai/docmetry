"""Small local OCR bridge shared by providers that need scanned-PDF support."""

from __future__ import annotations

import io

from .models import ExtractionOptions, Line, Page


def ocr_pdf_pages(
    content: bytes, *, options: ExtractionOptions, page_numbers: list[int] | None = None
) -> list[Page]:
    """Render selected PDF pages and return RapidOCR text with PDF coordinates."""
    import numpy as np
    import pypdfium2 as pdfium
    from rapidocr import RapidOCR

    document = pdfium.PdfDocument(io.BytesIO(content))
    selected = page_numbers or list(range(1, len(document) + 1))
    if len(document) > options.max_pages:
        raise ValueError(f"PDF has {len(document)} pages, max is {options.max_pages}")
    ocr = RapidOCR()
    pages: list[Page] = []
    for number in selected:
        if number < 1 or number > len(document):
            raise ValueError(f"OCR page {number} is outside PDF page range")
        page = document[number - 1]
        width, height = (float(value) for value in page.get_size())
        scale = 2.0
        image = np.asarray(page.render(scale=scale).to_pil().convert("RGB"))
        result = ocr(image)
        lines: list[Line] = []
        if result.boxes is not None:
            entries = sorted(
                zip(result.boxes, result.txts, result.scores),
                key=lambda entry: (float(entry[0][:, 1].min()), float(entry[0][:, 0].min())),
            )
            pixel_width, pixel_height = image.shape[1], image.shape[0]
            for box, text, score in entries:
                if float(score) < 0.2 or not str(text).strip():
                    continue
                left = float(box[:, 0].min()) * width / pixel_width
                top = float(box[:, 1].min()) * height / pixel_height
                right = float(box[:, 0].max()) * width / pixel_width
                bottom = float(box[:, 1].max()) * height / pixel_height
                lines.append(
                    Line(
                        index=len(lines),
                        text=str(text).strip(),
                        bbox=[left, top, right, bottom],
                    )
                )
        pages.append(
            Page(
                number=number,
                width=width,
                height=height,
                source="ocr",
                lines=lines,
            )
        )
    return pages
