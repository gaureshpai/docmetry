# Artifact contract

Extraction writes one versioned bundle per document:

```text
<OUTPUT_DIR>/<document_id>/
  artifact.json
  chunks.jsonl
  canonical.txt
  manifest.json
```

`artifact.json` contains the validated `DocumentArtifact`: parser identity,
media metadata, ordered pages, lines, blocks, tables, source tier, dimensions,
and errors. `manifest.json` records the input SHA-256, provider, package
versions, extraction options, and schema metadata.

Coordinates use `[x0, y0, x1, y1]` with a top-left origin in PDF points. Page
numbers are one-based. `canonical.txt` is the stable text surface.
`chunks.jsonl` contains deterministic, line-safe chunks whose character
offsets index into that text and whose anchors preserve page provenance.

Provider capabilities are best-effort. Missing tables, blocks, OCR metadata, or
coordinates are represented as empty or null fields, never guessed values.
