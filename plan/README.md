# Evaluation plan

The evaluator is contract-first. A system under test may be a local library,
CLI, service, or future package. It only needs to emit the documented JSON
contracts.

Questions and reference answers are generated at runtime by the Codex or Claude
Code skill from the source PDF and normalized extraction artifact. They are
local evaluation inputs, never committed repository data. An optional semantic
adapter can answer from extracted text and score the answer against the
PDF-grounded reference.

See `contracts.md` for the artifact shape and `dataset-authoring.md` for
focused truth cases.
