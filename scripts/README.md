# scripts/

This directory holds **repo-level tooling** that is not part of the data-pipeline
skill. The pipeline phase scripts (profile, quality, clean, eda, eda_notebook,
render_pdf) live with the skill at
`.claude/skills/data-pipeline/scripts/` — that is the single canonical home for
them; do not duplicate them here.

## Canonical (reusable, referenced by agents/skills)

- `generate_schema.py` — introspects a parquet/CSV table into a JSON schema
  contract for `/validate-schema`. Invoked as
  `python scripts/generate_schema.py <input> <output.json> [--strictness ...]`.
- `log_event.py` — appends one structured line to `logs/session.log`. Invoked as
  `python scripts/log_event.py <agent> <action> [detail ...]`.

The PDF renderer is **not** here — it is `pdf-renderer`'s entry point at
`.claude/skills/data-pipeline/scripts/render_pdf.py` (self-contained, fpdf2 +
Pillow, no CSS/headless browser).

## Promotion policy

If a script proves reusable across datasets, refactor it into a parameterised module under `scripts/` (no dataset name in the filename, no hardcoded paths) and reference it from the relevant specialist in `.claude/agents/` or `.claude/skills/`.

