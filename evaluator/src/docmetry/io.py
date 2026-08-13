"""Artifact and run-directory IO."""

from __future__ import annotations

import json
import hashlib
from datetime import UTC, datetime
from pathlib import Path

from .models import DocumentArtifact
from .chunks import canonical_text, chunk_artifact


def write_artifact(artifact: DocumentArtifact, output: Path) -> Path:
    """Write one validated artifact as human-readable versioned JSON."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        artifact.model_dump_json(indent=2, by_alias=True) + "\n", encoding="utf-8"
    )
    return output


def read_artifacts(directory: Path) -> list[DocumentArtifact]:
    """Load all artifact JSON files in stable filename order."""
    artifacts: list[DocumentArtifact] = []
    for path in sorted(directory.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (
            "document_id" in payload
            and "pages" in payload
            and path.name != "manifest.json"
        ):
            artifacts.append(DocumentArtifact.model_validate(payload))
    for path in sorted(directory.glob("*/artifact.json")):
        artifacts.append(
            DocumentArtifact.model_validate(
                json.loads(path.read_text(encoding="utf-8"))
            )
        )
    return artifacts


def write_bundle(
    artifact: DocumentArtifact, output: Path, *, input_path: Path, options: object
) -> Path:
    """Write the complete extraction bundle consumed by evaluation stages."""
    bundle = output / artifact.document_id
    bundle.mkdir(parents=True, exist_ok=True)
    write_artifact(artifact, bundle / "artifact.json")
    (bundle / "canonical.txt").write_text(canonical_text(artifact), encoding="utf-8")
    chunks = chunk_artifact(artifact)
    (bundle / "chunks.jsonl").write_text(
        "".join(chunk.model_dump_json() + "\n" for chunk in chunks), encoding="utf-8"
    )
    digest = hashlib.sha256(input_path.read_bytes()).hexdigest()
    manifest = {
        "schema": "extraction_bundle/v1",
        "document_id": artifact.document_id,
        "input": {
            "name": input_path.name,
            "sha256": digest,
            "bytes": input_path.stat().st_size,
        },
        "parser": artifact.parser.model_dump(),
        "options": options.model_dump()
        if hasattr(options, "model_dump")
        else str(options),
        "artifact": "artifact.json",
        "chunks": "chunks.jsonl",
        "canonical_text": "canonical.txt",
        "created_at": datetime.now(UTC).isoformat(),
    }
    (bundle / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return bundle


def find_artifacts(directory: Path) -> list[DocumentArtifact]:
    """Load artifact files from flat outputs or extraction bundle directories."""
    paths = sorted(directory.glob("*.json")) + sorted(directory.glob("*/artifact.json"))
    return [
        DocumentArtifact.model_validate(json.loads(path.read_text(encoding="utf-8")))
        for path in paths
        if path.name not in {"manifest.json"}
    ]
