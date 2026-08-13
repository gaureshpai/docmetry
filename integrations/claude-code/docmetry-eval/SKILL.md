---
name: docmetry-eval
description: Run local docmetry PDF extraction and evaluation benchmarks. Use when comparing PDF providers, extracting PDFs, running deterministic eval stages, inspecting ignored results, or optionally judging answers with Gemini, GPT, or Claude.
---

# Docmetry evaluation

Claude Code owns question generation for this skill. Read the PDF and extracted
artifact, create the JSONL question set described in the shared workflow, and
save it outside Git before running evaluation. Do not use a hosted model to
generate the questions.

Use the repository's `docmetry` CLI and `scripts/benchmark_providers.py`.
The shared source reference is `integrations/shared/docmetry-workflow.md` when
working from the docmetry checkout. The essential workflow is:

```bash
python scripts/benchmark_providers.py \
  --corpus "<CORPUS_DIR>" \
  --output "runs/provider-benchmark"
```

The default matrix is Docling, pypdf, pdfplumber, pdfminer, PDF Inspector, and
Firecrawl/AnyDoc. This works without an API key and runs local extraction plus
artifact-integrity checks. Add `--questions "<QUESTIONS_DIR>"` when authored
question files are available.

For a dataset-backed deterministic run, use:

```bash
docmetry run --all --offline \
  --dataset "<DATASET_DIR>" \
  --input "<OUTPUT_DIR>" \
  --output "runs/deterministic"
```

Optional semantic answer judges are selected with `--judge-provider gemini`,
`openai`, or `anthropic` and require credentials only for that explicit step.
They answer the Claude Code-generated questions and score the answers. They do
not replace Claude Code as the question author.

Run deterministic extraction and evaluation before any hosted semantic judge.
Keep PDFs, generated questions, API credentials, and reports outside Git.
Compare providers using identical source PDFs and identical question files.
Record provider failures explicitly and do not silently switch providers.
