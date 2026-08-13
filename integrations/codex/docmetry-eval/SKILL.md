---
name: docmetry-eval
description: Run and interpret local docmetry PDF extraction and evaluation benchmarks. Use when comparing PDF providers, extracting PDFs into bundles, running deterministic eval stages, inspecting ignored benchmark output, or optionally judging answers with Gemini, GPT, or Claude.
---

# Docmetry evaluation

Codex owns question generation for this skill. Read the PDF and extracted
artifact, create the JSONL question set described in the shared workflow, and
save it outside Git before running evaluation. Do not use a hosted model to
generate the questions.

Use the repository's existing CLI and benchmark runner. The shared source
reference is `integrations/shared/docmetry-workflow.md` when working from the
docmetry checkout; the core rules below remain self-contained after this skill
is copied into a local Codex skills directory.

Run:

```bash
python scripts/benchmark_providers.py \
  --corpus "<CORPUS_DIR>" \
  --output "runs/provider-benchmark"
```

The default matrix is Docling, pypdf, pdfplumber, pdfminer, PDF Inspector, and
Firecrawl/AnyDoc. This command works without an API key and runs local
extraction plus artifact-integrity checks. If an authored question directory
exists, add `--questions "<QUESTIONS_DIR>"` for evidence metrics.

For a dataset-backed deterministic run, use:

```bash
docmetry run --all --offline \
  --dataset "<DATASET_DIR>" \
  --input "<OUTPUT_DIR>" \
  --output "runs/deterministic"
```

Optional semantic answer judges are selected with `--judge-provider gemini`,
`openai`, or `anthropic` and require credentials only for that explicit step.
They answer the Codex-generated questions and score the answers. They do not
replace Codex as the question author.

Always keep source PDFs, generated questions, and reports in ignored or
external directories. Run deterministic extraction/evaluation first. Use a
hosted semantic adapter only when the user explicitly provides credentials and
requests it.

When comparing providers, use the same PDFs and question files for every
provider. Report extraction failures separately and never treat a fallback
provider as a successful result.
