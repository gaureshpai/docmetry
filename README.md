# docmetry

Commands below use placeholders such as `<CORPUS_DIR>` and `<OUTPUT_DIR>`.
Replace them with local paths before running.

`docmetry` is a standalone CLI and Python package for extracting PDFs into a
stable artifact contract and measuring document intelligence systems. It
evaluates produced artifacts, not the implementation that produced them.

The repository has three working areas:

- `plan/` contains the design and authoring contracts.
- `evaluator/` contains the installable package, extractor, evaluators, and tests.
- `integrations/` contains local Codex and Claude Code skills for the workflow.

The skills own question generation. Codex or Claude Code reads each PDF and
its extracted artifact, writes runtime-only question JSONL, and then runs the
evaluation. Hosted semantic adapters are optional answerers and judges, not
question authors.

## Quick start

For the complete copy-paste workflow, see [`RUN.md`](RUN.md). It keeps all
corpus, output, question, and dataset folders as placeholders.

```bash
python -m venv .venv
source .venv/bin/activate
pip install "docmetry[docling]"

docmetry providers
docmetry extract \
  --input <CORPUS_DIR>/<PDF_NAME>.pdf \
  --output <OUTPUT_DIR> \
  --provider docling \
  --ocr auto

docmetry run \
  --stage extraction \
  --dataset <DATASET_DIR> \
  --input <OUTPUT_DIR>
```

The extraction command creates `outputs/<document_id>/` containing:

```text
artifact.json    normalized document/page/line/table output
chunks.jsonl     deterministic page-safe chunks with provenance anchors
canonical.txt    stable text surface used by chunk offsets
manifest.json    provider, versions, input hash, options, and schema metadata
```

The core package is provider-neutral. Provider SDKs are optional and loaded only
when selected. An explicitly selected provider fails clearly when its package,
credentials, or runtime is unavailable; it never silently falls back.

## Providers

Install only the provider you need:

```bash
pip install "docmetry[docling]"        # layout, tables, local OCR
pip install "docmetry[pypdf]"           # lightweight native text
pip install "docmetry[pdfplumber]"      # positioned text and tables
pip install "docmetry[pdfminer]"        # layout-aware native text
pip install "docmetry[pdf-inspector]"   # positioned text and OCR metadata
pip install "docmetry[firecrawl]"       # Firecrawl AnyDoc Markdown
pip install "docmetry[all-providers]"
pip install "docmetry[gemini]"       # optional semantic judge
pip install "docmetry[openai]"       # optional GPT judge
pip install "docmetry[anthropic]"    # optional Claude judge
```

Select one explicitly:

```bash
docmetry extract --input <CORPUS_DIR>/<PDF_NAME>.pdf --output <OUTPUT_DIR> --provider pdf-inspector
docmetry extract --input <CORPUS_DIR>/<PDF_NAME>.pdf --output <OUTPUT_DIR> --provider firecrawl
```

All providers emit the same versioned `DocumentArtifact`. Providers preserve
text and page identity universally; tables, blocks, OCR source, and bounding
boxes are included whenever the selected provider exposes them. Missing
capabilities are represented as empty or null fields, never invented.

Corpus files, generated questions, and evaluation outputs are intentionally not
stored in this repository. Keep them in ignored local directories such as
`corpus/`, `questions/`, and `runs/`.

## Evaluation stages

Stages can run independently: `extraction`, `ocr`, `visual-coverage`, `layout`,
`classification`, `structured`, `chunks`, `provenance`, `entities`,
`relationships`, `temporal`, `contradictions`, `arithmetic`, `retrieval`,
`answer`, and optional semantic judging through `gemini`.

Run one stage:

```bash
docmetry run --stage chunks --dataset <DATASET_DIR> --input <OUTPUT_DIR>
```

Run all deterministic stages offline:

```bash
docmetry run --all --offline --dataset <DATASET_DIR> --input <OUTPUT_DIR>
```

Semantic judging is never included in `--all`. Run it explicitly with a
selected adapter and its API key. The final-answer boundary supports Gemini,
OpenAI GPT, and Anthropic Claude. These adapters answer from extracted text
and score against the question file; Codex or Claude Code creates that file.

## Agent skills

The local agent integrations are documented in
[`integrations/INSTALL.md`](integrations/INSTALL.md). They teach Codex and
Claude Code to run the existing local workflow; they do not host PDFs or
evaluation services. The shared instructions live in
[`integrations/shared/docmetry-workflow.md`](integrations/shared/docmetry-workflow.md).

Stages report `PASS`, `FAIL`, or `SKIPPED`. Empty stages are `SKIPPED`, missing
required inputs are failures, and provider or schema errors are reported in the
run output rather than treated as successful evaluations.

To compare every provider on every PDF, use the independent benchmark runner:

```bash
python scripts/benchmark_providers.py \
  --corpus <CORPUS_DIR> \
  --output runs/provider-benchmark
```

This writes ignored, repository-local output with one bundle per provider/PDF,
artifact-integrity metrics, and `summary.json`. Add
`--questions <QUESTIONS_DIR>` when authored or previously generated question
files are available to enable evidence metrics. The no-questions path requires
no model API key.
Add `--evaluate` and `--judge-provider openai` or `--judge-provider anthropic`
when the corresponding credentials are available to score final answers across
providers. The benchmark never stores the source PDFs in Git.

## Runtime evaluation data

Evaluation data is generated or supplied at runtime and is not committed:

```text
my-dataset/
  dataset.yaml
  ground_truth/
    extraction/
    ocr/
    visual_coverage/
    chunks/
    retrieval/
    answers/
```

For the primary workflow, the Codex or Claude Code skill generates question
cases from the source PDF and extracted artifact at runtime. Store generated
cases outside Git. The JSONL schema is documented in
[`integrations/shared/docmetry-workflow.md`](integrations/shared/docmetry-workflow.md).

```bash
cp -R integrations/codex/docmetry-eval ~/.codex/skills/
# Or install the Claude Code skill from integrations/claude-code.

# Ask the installed skill to inspect the PDF and artifact and write:
# <QUESTIONS_DIR>/<DOCUMENT_ID>.jsonl

docmetry evaluate-questions \
  --input <CORPUS_DIR>/<PDF_NAME>.pdf \
  --artifact <OUTPUT_DIR>/<DOCUMENT_ID> \
  --questions <QUESTIONS_DIR>/<DOCUMENT_ID>.jsonl \
  --output <RUNS_DIR>/<DOCUMENT_ID>.jsonl \
  --judge-provider anthropic
```

The skill creates answerable and unanswerable cases with reference answers,
required evidence, and source page references. The evaluator asks the selected
adapter to answer using only the extracted artifact, then scores that answer
against the PDF-grounded reference. Neither questions nor answers are checked
into the repository. The evaluator also verifies that the supplied PDF
SHA-256 matches the extraction manifest before evaluating.

## Python API

```python
from pathlib import Path
from docmetry import extract, list_providers

print(list_providers())
artifact = extract(Path("document.pdf"), provider="pypdf")
print(artifact.document_id, len(artifact.pages))
```

Custom providers can implement the `PdfProvider` protocol and normalize their
output into `DocumentArtifact` without changing the evaluator.

## Licensing and network behavior

The core package has no provider SDK requirement. Optional extras retain the
licenses and operational requirements of their upstream packages. Model-heavy
or hosted providers may require downloads, API credentials, and network access;
local providers can run offline. Explicit provider requests fail with a
diagnostic error when those requirements are missing.
