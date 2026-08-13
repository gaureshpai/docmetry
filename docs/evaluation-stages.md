# Evaluation stages

Every stage is independently runnable with `docmetry run --stage NAME`.

Deterministic stages cover extraction, OCR, visual coverage, layout, chunks,
provenance, classification, structured fields, entities, relationships,
temporal facts, contradictions, arithmetic, retrieval, and answerability.

Gemini, OpenAI GPT, and Anthropic Claude are optional final semantic judges.
Codex or Claude Code generates the runtime question file and its PDF-grounded
reference answers. The selected adapter receives that reference, required
evidence, and a candidate answer. None is used by offline deterministic runs.
