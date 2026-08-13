# PDF providers

Docmetry uses explicit provider selection and normalizes every result into the
same `DocumentArtifact` contract. Install only the provider extras needed for a
run.

`docmetry` normalizes provider output into `DocumentArtifact` and does not make
the evaluator depend on any provider implementation.

| Provider | Extra | Strength | Network |
| --- | --- | --- | --- |
| Docling | `docling` | layout, tables, local OCR | usually local |
| pypdf | `pypdf` | lightweight native text | local |
| pdfplumber | `pdfplumber` | positioned text and tables | local |
| pdfminer.six | `pdfminer` | layout-aware native text | local |
| PDF Inspector | `pdf-inspector` | positioned text and OCR routing | local |
| Firecrawl AnyDoc | `firecrawl` | Markdown reading order | local package; check upstream runtime |

Select providers explicitly with `--provider`. A selected provider never
silently falls back to another provider. This makes provider comparisons and
regression reports reproducible.

The benchmark runner compares all six providers with the same source PDFs:
`docling`, `pypdf`, `pdfplumber`, `pdfminer`, `pdf-inspector`, and `firecrawl`.
Provider failures remain visible in benchmark output.

Providers may not expose every capability. The common contract requires page
identity and text. Tables, blocks, OCR source, and bounding boxes are
best-effort and are left empty or null when unavailable.

The current AnyDoc runtime exposes document-level Markdown. The Firecrawl
adapter preserves that output on the first normalized page and does not invent
page-level Markdown boundaries.
