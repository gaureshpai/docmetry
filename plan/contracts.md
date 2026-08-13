# Contracts

The contracts separate extraction, question authoring, and answer judging.

The canonical extraction output is a `DocumentArtifact` JSON object. It has a
document id, parser identity, media metadata, and ordered pages. Pages contain
ordered lines, layout blocks, tables, source tier, dimensions, and failure
markers. Bounding boxes use `[x0, y0, x1, y1]` with a top-left origin.

Extraction produces a bundle with `artifact.json`, `chunks.jsonl`,
`canonical.txt`, and `manifest.json`. Evaluation input directories may contain
flat artifacts or these nested bundles. Evaluators must fail clearly when their
required fields are absent and report empty stages as `SKIPPED`.

Provider adapters are selected explicitly and normalize best-effort output into
this contract. Missing provider capabilities are null or empty, never guessed.

The Codex and Claude Code skills generate runtime question JSONL with `id`,
`question`, `answerable`, `expected_answer`, `required_evidence`, and one-based
`source_pages`. Hosted semantic adapters consume these records but do not
author or silently alter them.

Chunk requirements express evidence that must remain in the same chunk rather
than freezing one implementation's exact boundaries.
