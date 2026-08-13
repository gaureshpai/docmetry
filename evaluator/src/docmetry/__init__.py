"""Standalone document evaluation toolkit."""

from .models import (
    Block,
    DocumentArtifact,
    Line,
    Page,
    Table,
    TableCell,
)
from .extractor import extract
from .providers import ProviderError, get_provider, list_providers

__all__ = [
    "Block",
    "DocumentArtifact",
    "Line",
    "Page",
    "Table",
    "TableCell",
    "extract",
    "get_provider",
    "list_providers",
    "ProviderError",
]
