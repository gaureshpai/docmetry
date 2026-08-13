"""Versioned, storage-neutral document and evaluation models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_ID = "document_artifact/v1"
BBox = list[float]
PageSource = Literal["native", "ocr", "vision"]
MediaKind = Literal["pdf", "docx", "xlsx", "image", "eml", "msg", "text"]
BlockType = Literal[
    "paragraph", "table", "title", "header", "footer", "figure", "annotation"
]


class Line(BaseModel):
    index: int = Field(ge=0)
    text: str
    bbox: BBox | None = None
    block: int | None = None
    words: list[dict[str, object]] | None = None


class Block(BaseModel):
    id: int = Field(ge=0)
    type: BlockType
    bbox: BBox | None = None
    lines: list[int] = Field(default_factory=list)


class TableCell(BaseModel):
    row: int = Field(ge=0)
    column: int = Field(ge=0)
    text: str
    bbox: BBox | None = None
    row_span: int = Field(default=1, ge=1)
    column_span: int = Field(default=1, ge=1)


class Table(BaseModel):
    block: int = Field(ge=0)
    rows: int = Field(ge=0)
    columns: int = Field(ge=0)
    cells: list[TableCell] = Field(default_factory=list)


class Page(BaseModel):
    number: int = Field(ge=1)
    width: float | None = None
    height: float | None = None
    rotation: int = 0
    source: PageSource = "native"
    lines: list[Line] = Field(default_factory=list)
    blocks: list[Block] = Field(default_factory=list)
    tables: list[Table] = Field(default_factory=list)
    truncated: bool = False
    error: str | None = None


class ParserInfo(BaseModel):
    name: str
    version: str


class MediaInfo(BaseModel):
    kind: MediaKind
    pages: int = Field(ge=0)


class DocumentArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_id: Literal["document_artifact/v1"] = Field(
        default=SCHEMA_ID, alias="schema"
    )
    document_id: str
    parser: ParserInfo
    media: MediaInfo
    pages: list[Page] = Field(default_factory=list)
    metadata: dict[str, object] = Field(default_factory=dict)


class ExtractionOptions(BaseModel):
    max_file_mb: int = Field(default=100, ge=1)
    max_pages: int = Field(default=500, ge=1)
    ocr_pages: list[int] = Field(default_factory=list)
    vision_pages: list[int] = Field(default_factory=list)
    vision_model: str | None = None
    ocr: str = "auto"
