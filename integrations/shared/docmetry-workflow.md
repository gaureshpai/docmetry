# Docmetry local workflow

Use the repository CLI and benchmark runner. Do not create a hosted service,
upload PDFs by default, or commit runtime data.

## Agent-owned question generation

When this workflow is run through the Codex or Claude Code skill, the agent
must generate the questions. Do not delegate question authoring to Gemini,
OpenAI, or Anthropic through `docmetry generate-questions`.

The agent reads the source PDF and the extracted `canonical.txt`, then writes
runtime-only JSONL. Each line must contain:

```json
{"id":"q-001","question":"...","answerable":true,"expected_answer":"...","required_evidence":["..."],"source_pages":[1]}
```

Generate a balanced set of answerable and unanswerable questions. Use the PDF
as the source of truth, use the artifact to check extraction coverage, never
invent an answer, and leave `expected_answer` empty for unanswerable cases.
`source_pages` is one-based. Keep the file outside Git, for example at
`<QUESTIONS_DIR>/<DOCUMENT_ID>.jsonl`.

## Extraction and deterministic evaluation

Run the full provider matrix without any API key or generated questions:

```bash
python scripts/benchmark_providers.py \
  --corpus "<CORPUS_DIR>" \
  --output "runs/provider-benchmark"
```

The six default providers are `docling`, `pypdf`, `pdfplumber`, `pdfminer`,
`pdf-inspector`, and `firecrawl`. Results are written below ignored `runs/`.
This performs local extraction plus artifact-integrity checks. Results are
marked `artifact_only` when no question directory is supplied. Use the
deterministic result file first when selecting a provider.

If the agent has generated a question file, add:

```bash
--questions "<QUESTIONS_DIR>"
```

For a complete deterministic dataset evaluation, run the CLI directly:

```bash
docmetry run --all --offline \
  --dataset "<DATASET_DIR>" \
  --input "<OUTPUT_DIR>" \
  --output "runs/deterministic"
```

This command does not need any model API key.

Run individual extraction stages with `docmetry extract` and individual eval
stages with `docmetry run --stage <STAGE>`. Never silently substitute a missing
provider.

## Optional semantic answer judges

Semantic judging is not part of offline evaluation. Select exactly one adapter:

```bash
docmetry evaluate-questions \
  --input "<PDF>" \
  --artifact "<BUNDLE>" \
  --questions "<QUESTIONS_JSONL>" \
  --output "runs/<RESULT>.jsonl" \
  --judge-provider gemini
```

Supported values are:

- `gemini`, using `GEMINI_API_KEY` and `DOCMETRY_GEMINI_MODEL`.
- `openai` or `gpt`, using `OPENAI_API_KEY` and `DOCMETRY_OPENAI_MODEL`.
- `anthropic` or `claude`, using `ANTHROPIC_API_KEY` and
  `DOCMETRY_ANTHROPIC_MODEL`.

Install only the selected optional extra: `docmetry[gemini]`,
`docmetry[openai]`, or `docmetry[anthropic]`. These adapters answer questions
from extracted text and score answers against the agent-authored references.
They do not author the skill's question set. API calls must be explicit and
must never create ground truth implicitly outside the generated runtime file.

## Provider selection

Prefer the provider with the best required-evidence recall and page/source
coverage. Use layout and bounding-box support as a tie-breaker. Treat semantic
scores as provider-comparison evidence only when every provider was evaluated
with the same questions, model, and rubric.
