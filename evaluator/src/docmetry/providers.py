"""Provider-neutral PDF extraction registry.

Provider SDKs are imported only when selected, keeping the core package small
and making missing optional dependencies actionable.
"""

from __future__ import annotations

import io
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Protocol

from .models import (
    DocumentArtifact,
    ExtractionOptions,
    Line,
    MediaInfo,
    Page,
    ParserInfo,
)


class ProviderError(RuntimeError):
    """A provider could not produce a normalized artifact."""


class PdfProvider(Protocol):
    name: str

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact: ...


def _version(package: str) -> str:
    try:
        return version(package)
    except PackageNotFoundError:
        return "unknown"


def _missing(name: str, extra: str, error: Exception) -> ProviderError:
    return ProviderError(
        f"provider {name!r} requires optional dependency {extra!r}: {error}"
    )


def _simple_artifact(
    document_id: str, provider: str, pages: list[Page], package: str
) -> DocumentArtifact:
    return DocumentArtifact(
        document_id=document_id,
        parser=ParserInfo(name=provider, version=f"{_version(package)}+docmetry-0.2"),
        media=MediaInfo(kind="pdf", pages=len(pages)),
        pages=pages,
        metadata={"provider": provider, "package": package},
    )


class PypdfProvider:
    name = "pypdf"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content))
            if len(reader.pages) > options.max_pages:
                raise ProviderError(
                    f"PDF has {len(reader.pages)} pages, max is {options.max_pages}"
                )
            pages: list[Page] = []
            for number, raw_page in enumerate(reader.pages, 1):
                text = raw_page.extract_text() or ""
                lines = [
                    Line(index=i, text=line)
                    for i, line in enumerate(text.splitlines())
                    if line.strip()
                ]
                pages.append(Page(number=number, source="native", lines=lines))
            return _simple_artifact(document_id, self.name, pages, "pypdf")
        except ProviderError:
            raise
        except Exception as error:
            raise ProviderError(f"pypdf extraction failed: {error}") from error


class PdfplumberProvider:
    name = "pdfplumber"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            import pdfplumber
        except ImportError as error:
            raise _missing(self.name, "pdfplumber", error) from error
        try:
            pages: list[Page] = []
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                if len(pdf.pages) > options.max_pages:
                    raise ProviderError(
                        f"PDF has {len(pdf.pages)} pages, max is {options.max_pages}"
                    )
                for number, raw_page in enumerate(pdf.pages, 1):
                    words = raw_page.extract_words() or []
                    lines = [
                        Line(
                            index=i,
                            text=str(word.get("text", "")),
                            bbox=[
                                float(word["x0"]),
                                float(word["top"]),
                                float(word["x1"]),
                                float(word["bottom"]),
                            ],
                        )
                        for i, word in enumerate(words)
                        if str(word.get("text", "")).strip()
                    ]
                    pages.append(
                        Page(
                            number=number,
                            width=float(raw_page.width),
                            height=float(raw_page.height),
                            lines=lines,
                        )
                    )
            return _simple_artifact(document_id, self.name, pages, "pdfplumber")
        except ProviderError:
            raise
        except Exception as error:
            raise ProviderError(f"pdfplumber extraction failed: {error}") from error


class PdfminerProvider:
    name = "pdfminer"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            from pdfminer.high_level import extract_pages
            from pdfminer.layout import LTTextContainer
        except ImportError as error:
            raise _missing(self.name, "pdfminer", error) from error
        try:
            pages: list[Page] = []
            for number, layout in enumerate(extract_pages(io.BytesIO(content)), 1):
                if number > options.max_pages:
                    raise ProviderError(f"PDF exceeds max_pages={options.max_pages}")
                lines: list[Line] = []
                for item in layout:
                    if isinstance(item, LTTextContainer):
                        for text in item.get_text().splitlines():
                            if text.strip():
                                box = [
                                    float(item.x0),
                                    float(layout.height - item.y1),
                                    float(item.x1),
                                    float(layout.height - item.y0),
                                ]
                                lines.append(
                                    Line(index=len(lines), text=text.strip(), bbox=box)
                                )
                pages.append(
                    Page(
                        number=number,
                        width=float(layout.width),
                        height=float(layout.height),
                        lines=lines,
                    )
                )
            return _simple_artifact(document_id, self.name, pages, "pdfminer.six")
        except ProviderError:
            raise
        except Exception as error:
            raise ProviderError(f"pdfminer extraction failed: {error}") from error


class DoclingProvider:
    name = "docling"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            from .extractor import _parse_pdf

            pages = _parse_pdf(content, document_id, ocr=False, pages=None)
            if options.ocr == "always" and pages:
                pages = _parse_pdf(
                    content, document_id, ocr=True, pages=[p.number for p in pages]
                )
            elif options.ocr == "pages" and options.ocr_pages:
                ocr_pages = {
                    p.number: p
                    for p in _parse_pdf(
                        content, document_id, ocr=True, pages=options.ocr_pages
                    )
                }
                pages = [ocr_pages.get(p.number, p) for p in pages]
            return DocumentArtifact(
                document_id=document_id,
                parser=ParserInfo(
                    name=self.name, version=f"{_version('docling')}+docmetry-0.2"
                ),
                media=MediaInfo(kind="pdf", pages=len(pages)),
                pages=pages,
                metadata={"provider": self.name},
            )
        except ProviderError:
            raise
        except ImportError as error:
            raise _missing(self.name, "docling", error) from error
        except Exception as error:
            raise ProviderError(f"docling extraction failed: {error}") from error


class PdfInspectorProvider:
    name = "pdf-inspector"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            from .provider_inspector import extract_pdf_inspector

            return extract_pdf_inspector(
                content, document_id=document_id, options=options
            )
        except ImportError as error:
            raise _missing(self.name, "pdf-inspector", error) from error
        except Exception as error:
            if isinstance(error, ProviderError):
                raise
            raise ProviderError(f"pdf-inspector extraction failed: {error}") from error


class FirecrawlProvider:
    name = "firecrawl"

    def extract(
        self,
        content: bytes,
        *,
        document_id: str,
        options: ExtractionOptions,
        file_name: str,
    ) -> DocumentArtifact:
        try:
            from .provider_firecrawl import extract_firecrawl

            return extract_firecrawl(
                content, document_id=document_id, options=options, file_name=file_name
            )
        except ImportError as error:
            raise _missing(self.name, "firecrawl-anydoc", error) from error
        except Exception as error:
            if isinstance(error, ProviderError):
                raise
            raise ProviderError(f"firecrawl extraction failed: {error}") from error


_FACTORIES = {
    "docling": DoclingProvider,
    "pypdf": PypdfProvider,
    "pdfplumber": PdfplumberProvider,
    "pdfminer": PdfminerProvider,
    "pdfminer.six": PdfminerProvider,
    "pdf-inspector": PdfInspectorProvider,
    "pdf_inspector": PdfInspectorProvider,
    "firecrawl": FirecrawlProvider,
    "firecrawl-anydoc": FirecrawlProvider,
}


def list_providers() -> list[str]:
    return ["docling", "pypdf", "pdfplumber", "pdfminer", "pdf-inspector", "firecrawl"]


def get_provider(name: str) -> PdfProvider:
    key = name.strip().lower()
    factory = _FACTORIES.get(key)
    if factory is None:
        available = ", ".join(list_providers())
        raise ProviderError(f"unknown provider {name!r}; choose one of: {available}")
    return factory()


def extract_with_provider(
    input_path: Path,
    *,
    provider: str,
    document_id: str | None = None,
    options: ExtractionOptions | None = None,
) -> DocumentArtifact:
    options = options or ExtractionOptions()
    content = input_path.read_bytes()
    if len(content) > options.max_file_mb * 1024 * 1024:
        raise ProviderError(f"file exceeds max_file_mb={options.max_file_mb}")
    identifier = document_id or input_path.stem
    artifact = get_provider(provider).extract(
        content, document_id=identifier, options=options, file_name=input_path.name
    )
    artifact.metadata.update(
        {"input_file": input_path.name, "provider_requested": provider}
    )
    return artifact
