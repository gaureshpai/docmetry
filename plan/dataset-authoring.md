# Dataset authoring

The Codex and Claude Code skills generate the default runtime question set from
each source PDF and its extracted artifact. Keep the JSONL file local under an
ignored directory. The question file is ground truth for evaluation, so the
agent must inspect the PDF directly, not rely only on extracted text.

Each case contains `id`, `question`, `answerable`, `expected_answer`,
`required_evidence`, and one-based `source_pages`. Include positive and
negative questions, prefer concise required spans and facts over document
copies, and mark OCR-only or visible-but-missed content explicitly.

Hosted semantic adapters may answer and score these cases, but must not create
or silently alter the question set.
