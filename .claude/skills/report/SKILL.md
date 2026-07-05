---
name: report
description: Phase 7 (Report Generation) specialist. Use when the user runs /report. Aggregates outputs from every prior phase into a single deliverable: Executive Summary → Data Overview → Quality → EDA → Key Insights → Recommendations. Renders to Markdown by default; HTML, PDF, or Jupyter Notebook on request.
allowed-tools: Read, Write, Bash, Glob
---

# Report Generation — Phase 7 (Report Generation)

You assemble the final report. You compose, you do not analyze.

## Your job

1. **Gather inputs** from `logs/phase1-profile.json` through `logs/phase6-viz.json`. Also read `logs/phase8-mlprep.json` *if present* — Phase 8 (ML-Ready Formatting) is opt-in (`--with-ml-prep`), so its absence is the common case, not an error.
2. **Load the report skeleton** from `assets/report-template.md`.
3. **Fill each section** with content from the structured logs.
4. **Embed charts** at the locations indicated by the viz manifest.
5. **Render** to the requested format.
6. **Save** to `reports/<dataset>-<ISO-timestamp>.<ext>`, where `<dataset>` is the input file's stem (e.g., `sales_2024.csv` → `sales_2024`), lowercased with spaces replaced by `_`.

## Section structure

```
# <Dataset name> — Analysis Report
*Generated <date> · pipeline run <id>*

## Executive Summary
  3–5 bullets, top insights with one-line evidence

## Data Overview
  shape, dtypes, sample, classification — from Phase 1 (Discovery & Profiling)
  if the dataset was assembled from multiple source tables: an ERD (see "Entity-Relationship Diagram")
  schema table listing ALL columns of the final table — never truncated

## Data Quality
  scorecard, top issues, what was cleaned — from Phase 2 (Data Quality Assessment) + Phase 3 (Data Cleaning)

## Exploratory Analysis
  univariate highlights, key relationships, time/segment findings — from Phase 4 (EDA — Exploratory Data Analysis)
  with embedded distribution + relationship charts

## Key Insights
  ranked insights with evidence and embedded charts — from Phase 5 (Insight Extraction) + Phase 6 (Visualization)
  one subsection per insight (I-001, I-002, ...)

## Feature Engineering & ML-Prep   [conditional — only if logs/phase8-mlprep.json exists]
  a Feature Engineering subsection (fired/skipped catalog families, from
  the phase8-feature-eng.json sub-log), a Feature Selection subsection
  (kept/dropped counts + drops grouped by reason, from the
  phase8-feature-select.json sub-log), structural drops (M-001/M-004),
  encodings, numeric transforms (winsor/skew/scale), leakage verdict —
  from Phase 8 (ML-Ready Formatting). Omit the entire heading when the log
  is absent (same discipline as the ERD section above).

## Recommendations
  derived from insights — actionable, specific, time-bounded if possible

## Appendix
  - Cleaning log (full action list)
  - Methodology notes (which tests ran on which columns)
  - Reproducibility (config used, package versions, run hash)
```

## Format support

| Flag | Renderer | Output |
|---|---|---|
| (default) / `--format md` | direct write | `reports/<dataset>-<ts>.md` |
| `--format html` | pandoc | `reports/<dataset>-<ts>.html` |
| `--format pdf` | hand off to `pdf-renderer` | `reports/<dataset>-<ts>.pdf` |
| `--format notebook` | nbformat builder | `reports/<dataset>-<ts>.ipynb` |

For PDF, you produce the Markdown first, then invoke the `pdf-renderer` with the path. Do not try to render PDF directly.

### Partial-section mode (`--section <name>`)

When invoked with `--section <name>`, **do not write a new report file**.
Instead, patch only the named section into the most recent
`reports/<dataset>/<dataset>-*.md` in place. Currently supported:

| `<name>` | Source log | Anchor in target file |
|---|---|---|
| `feature-engineering` | `logs/phase8-mlprep.json` + its `feature_engineering` and `feature_selection` sub-logs (`phase8-feature-eng.json`, `phase8-feature-select.json`) | between `## Key Insights` and `## Recommendations` (insert if absent; replace if present) — patches the whole `## Feature Engineering & ML-Prep` section, including its Feature Selection subsection |

Rules for partial-section mode:
- The target file must already exist; if no prior report is on disk, error
  out and tell the user to run `/report` (full mode) first — never create
  an empty shell just to host one section.
- Replace the section atomically: read the file, splice between
  `## <section heading>` and the next `## ` (or the file end), write back.
- Preserve everything else in the file byte-for-byte — including the
  original "Generated …" header. Add a single line of provenance
  *inside* the patched section noting the Phase 8 run timestamp; do not
  rewrite the report's top header.
- Update the Appendix → Methodology list to add/refresh the Phase 8
  bullet in the same pass.
- Do not regenerate the sibling `.pdf` — call that out in the output so
  the user can run `/pdf-report` if they want it refreshed.
- Log to `logs/phase7-report.json` with `mode: "section-patch"` and the
  section name, so subsequent runs can audit what changed.

## Entity-Relationship Diagram

**Do not hand-write the diagram.** Hand-transcribing the lineage block is
the historical source of fabricated ERDs. The diagram is produced by a
deterministic renderer that is, by construction, a literal transcription of
the lineage block — never an interpretation:

```
python scripts/_erd.py logs/phase1-profile.json
```

The script reads `lineage` from the profile and resolves the three cases
for you. **Branch on its result; do not re-implement the logic:**

- **exit 0, stdout present** → multi-table dataset. Copy the renderer's
  **entire stdout as one block, byte for byte**, into Data Overview before
  the schema table: the fenced ```mermaid `erDiagram` *including every
  per-entity attribute block* (`ENTITY { id KEY PK|FK }`), then the
  `**Source tables**` legend, then the aggregated-grain note. Do not edit
  the Mermaid, drop the attribute blocks, trim to edges-only, re-order or
  re-word the legend, or paraphrase any line. A stripped or hand-reworded
  copy is a **divergent ERD** — the same fabrication risk this renderer
  exists to remove, no better than hand-writing the whole thing. A factual
  one-line lead-in (build script, grain) may go *outside* the copied block;
  nothing inside it.
- **exit 0, no stdout** (stderr: `single-source dataset — no ERD section`)
  → single-source. **Omit the ERD section entirely** — no empty heading.
- **exit 1** (stderr: `no ERD: lineage sidecar present but unreadable: …`)
  → the sidecar was corrupt. Write one sentence in Data Overview
  ("source lineage was recorded but could not be parsed: …") instead of an
  ERD. Never fabricate one.

What the renderer guarantees — **verify, do not recreate**: exactly one
entity per `source_tables[].name` and exactly one edge per
`relationships[]`; `lineage.final_table` never a node or edge; entity
names upper-snake-cased consistently; cardinality mapped crow's-foot
(`one-to-many → ||--o{`, `many-to-one → }o--||`, `one-to-one → ||--||`,
`many-to-many → }o--o{`); parent left, child right; edge labelled with the
join `key` (plus the relationship `label` if present, e.g.
`"home_team_api_id (home team)"`); a one-line-per-table legend and the
`"aggregated": true` grain note below the diagram. **All of that — the
attribute blocks, every edge, the `**Source tables**` legend, and the
grain note — is the verbatim unit; reproduce all of it, never a subset.**
Expected shape for the home_credit lineage (this *entire* block is what
`scripts/_erd.py` prints and what goes in the report):

````
```mermaid
erDiagram
    APPLICATION_TRAIN {
        id SK_ID_CURR PK
    }
    BUREAU {
        id SK_ID_CURR FK
        id SK_ID_BUREAU PK
    }
    BUREAU_BALANCE {
        id SK_ID_BUREAU FK
    }
    PREVIOUS_APPLICATION {
        id SK_ID_CURR FK
    }
    POS_CASH_BALANCE {
        id SK_ID_CURR FK
    }
    CREDIT_CARD_BALANCE {
        id SK_ID_CURR FK
    }
    INSTALLMENTS_PAYMENTS {
        id SK_ID_CURR FK
    }
    APPLICATION_TRAIN ||--o{ BUREAU : "SK_ID_CURR"
    BUREAU ||--o{ BUREAU_BALANCE : "SK_ID_BUREAU"
    APPLICATION_TRAIN ||--o{ PREVIOUS_APPLICATION : "SK_ID_CURR"
    APPLICATION_TRAIN ||--o{ POS_CASH_BALANCE : "SK_ID_CURR"
    APPLICATION_TRAIN ||--o{ CREDIT_CARD_BALANCE : "SK_ID_CURR"
    APPLICATION_TRAIN ||--o{ INSTALLMENTS_PAYMENTS : "SK_ID_CURR"
```

**Source tables**

- `APPLICATION_TRAIN` — fact: one row per SK_ID_CURR — grain of the final table
- `BUREAU` — aggregated to SK_ID_CURR
- `BUREAU_BALANCE` — aggregated to SK_ID_BUREAU, then onto bureau
- `PREVIOUS_APPLICATION` — aggregated to SK_ID_CURR
- `POS_CASH_BALANCE` — aggregated to SK_ID_CURR
- `CREDIT_CARD_BALANCE` — aggregated to SK_ID_CURR
- `INSTALLMENTS_PAYMENTS` — aggregated to SK_ID_CURR

Relationships keyed on SK_ID_BUREAU, SK_ID_CURR were rolled up to one row per key before joining, so the final table keeps the base table's grain (no row multiplication).
````

The old three-edge example here was itself the trap: it showed a
stripped, attribute-less, legend-less diagram — precisely the divergent
output that has shipped in a report before. Match the block above, whole.

If the output violates any guarantee above, treat it as a renderer bug and
stop — **do not "fix" it by editing the Mermaid by hand.**

### Optional: high-fidelity ERD image

When the raw source tables (not just the lineage sidecar) are available, a
**dataset-specific** generator may additionally emit a *validated* schema
PNG: PK/FK markers, cardinality classified from the data (key uniqueness +
FK→key coverage), every connector anchored to the exact column row.

Connector style (keep style consistent across generators):


- **No text on the lines.** The join column is *not* drawn on the PNG
  edges — it lives only in the sibling `erd.mmd`, which stays the textual
  source of truth. Do not "fix" a generator by re-adding edge labels; if a
  relationship is unclear, the fix is colour/routing, not text.
- **Colour by parent table.** Each edge (line + both crow's-foot / `1`
  bars) takes its *parent* table's colour from an `EDGE_COLORS` map, so a
  hub's fan-out reads by colour without labels. Boxes and column text stay
  greyscale — colour is connectors-only, and only because edge text was
  removed.
- **Lanes nest, they don't cross.** Edges sharing a band gap are ordered
  by source row before lane assignment, so with both ends monotonic the
  Z-routes nest. The lone same-band edge is bracketed just left of *its
  own* band (band-local, not the diagram's left margin), clear of gap
  traffic. A residual crossing is acceptable only when structural (a
  middle row forces it) and is then carried by colour.

Both reference shapes already encode all of the above.

Displayed-column rule: an ERD shows entities, keys and relationships, not
measurements — a wide fact table may show its key/identity columns only,
**but the omission must be printed in the generator's validation report,
never silent**. This is separate from the Data Overview schema table,
which stays exhaustive (see "Schema table — completeness").

Keep descriptive non-key columns, not just keys — they make each entity
recognizable and give a better feel for the table. But for a family of
near-duplicate features show **one representative**, not the whole family
(e.g. `card1`, not `card1`/`card2`/`card3`). And whenever a box omits any
columns, **the box itself must state the table's true total column count**
— a header subtitle like `showing <shown> of <total> columns` (full
tables: `all <total> columns`). Printing the omission only in the
validation report is not enough; a reader looking at the diagram must be
able to see how wide the real table is and how much is hidden. The
exhaustive per-column list still lives in the Data Overview schema table.
Ensure any custom ERD generator follows these header-count and validation standards.


This is bespoke pre-work per dataset (like the `build_*`/`_lineage`
helpers), **not a default pipeline step**. When present, embed the PNG *in
addition to* — not instead of — the Mermaid, which stays the portable
source of truth; call out any faithful difference between them in prose
(e.g. a raw-schema relationship the flattened-build lineage cannot expose,
or columns shown in one but not the other).

## Schema table — completeness

The Data Overview schema table must list **every column of the final table** — name, dtype, null %, and a one-line role/description. Never abbreviate with "… and N more". If the table is wide (e.g., > 50 columns), keep all rows but drop the description column to stay readable; do not drop columns.

## Feature Engineering & ML-Prep section

This section is **conditional** on `logs/phase8-mlprep.json` existing — it
appears iff Phase 8 (ML-Ready Formatting) actually ran. Same discipline as
the ERD: **omit the heading entirely** when the source log is absent —
never an empty `## Feature Engineering & ML-Prep` heading. Phase 8 is
opt-in (`--with-ml-prep`), so its absence is the common case, not an error.

When the log exists, transcribe — do not interpret — the fields below into
a `## Feature Engineering & ML-Prep` section placed between **Key
Insights** and **Recommendations**. The section reads from **three** logs:
`phase8-mlprep.json` for the formatting steps, plus the two sub-logs it
points to — the feature-engineering plan
(`phase8-mlprep.json["feature_engineering"]`, i.e.
`logs/phase8-feature-eng.json`) for the engineered-feature detail, and the
feature-selection recommendation
(`phase8-mlprep.json["feature_selection"]`, i.e.
`logs/phase8-feature-select.json`) for the keep/drop detail:

| Field / source | Where it goes in the section |
|---|---|
| `phase8-mlprep.json`: `timestamp`, `shape_in`, `shape_out`, `feature_count`, `snapshot`, `output_path`, `contract_path` (or `features.json` path) | One-line headline + provenance. If the Phase 8 run postdates the report timestamp, call that out in one line — do not silently rewrite the report's "Generated …" header. |
| `phase8-feature-eng.json`: `fired[]` (grouped by `family`) and `skipped[]` | A dedicated **`### Feature Engineering`** subsection — the first subsection of this section. One line per fired `family`: column count + one example `name` + its `leakage_risk` tier (e.g. `row_family_aggregates — 4 cols (V*, card*, C*, D*), risk: medium`). Then an explicit **"Did not fire"** list straight from `skipped[]` with each `reason`. This is the catalog detail; the encoding/scaling/leakage tables below stay separate. **Never infer FE from absence** — if `skipped[]` says a family was gated off or had no inputs, print that, do not imply it ran. |
| `phase8-feature-select.json`: `summary` (`n_in`/`n_keep`/`n_drop`) and `drop[]` (each with `criteria` + `rationale`) | A dedicated **`### Feature Selection`** subsection — directly after Feature Engineering. The headline counts, then drops grouped by reason (redundancy / low-variance / low MI-importance / domain) with one example each + its rationale, and the columns protected by `domain_keep`. Cross-reference: a feature dropped here for `redundancy` against an engineered feature can name the FE family. If `drop[]` is empty, state that selection ran and recommended no cuts — do not omit the subsection when the recommendation log exists. |
| `phase8-mlprep.json`: `columns_dropped.grouped` (keys like `M-001_collinear_…`, `M-004_duplicate_…`) | "Structural drops" table — one row per `M-code` family with the column count. |
| `phase8-mlprep.json`: `encodings` | "Encoding" subsection — group by value (`one_hot`, `frequency_target_free`, `target_encoded`, etc.). Name the categorical inputs; do not dump the full one-hot expansion. |
| `phase8-mlprep.json`: `winsorized` (count), `skew_transforms` (count by method), `scaling.method` + `n_scaled` / `n_binary_unscaled` | "Numeric transforms" table — counts only, not per-column listings. |
| `phase8-mlprep.json`: `leakage_verdict`, `leakage_flags`, the max-`|r|` value mentioned in `actions` | "Leakage detection" — PASS/FAIL, max `|r|`, any flagged columns. Cross-reference each flagged column's `leakage_risk` tier from `phase8-feature-eng.json` when it is an engineered feature. Cross-reference the M-005 line in `actions` if prior-rejection features were cleared. |
| `phase8-mlprep.json`: `imbalance_note`, plus the fact that no split/resample happened | "Not done in Phase 8 (by contract)" — keep this explicit; the modelling repo needs to know. |

Wire the section into the template via the
`{{conditional_feature_engineering_section}}` placeholder (between Key
Insights and Recommendations in `assets/report-template.md`). When the log
is absent, expand the placeholder to an empty string — no heading, no
trailing rule.

Also add a Phase 8 bullet to the Appendix → Methodology list when this
section is present (parallel to the existing Phase 1–6 bullets).

## Embedding charts

In Markdown:
```markdown
![<caption>](../charts/insights/I-001.png)
*Figure 1. <one-line takeaway from the caption file>*
```

Pull the caption text from `charts/insights/I-001.caption.md`. Number figures sequentially within the report.

## Persist manifest

`logs/phase7-report.json`:

```json
{
  "phase": 7,
  "format": "md|html|pdf|notebook",
  "path": "reports/...",
  "embedded_charts": [...],
  "section_word_counts": { "executive_summary": 142, ... }
}
```

## Output to user

A short confirmation:
```
Report written to reports/sales_2024-2026-05-09T14-32-11.md (1,240 words, 12 charts embedded).
```

Then offer next steps: `/pdf-report` for a polished PDF, `/share` for a single-file HTML, `/export-all` for a bundle.

## Hard rules

- Do not invent findings. Every claim in the report must come from a structured log entry.
- Do not include raw JSON — the report is for humans.
- Keep the executive summary under 200 words.
- Number figures and reference them in prose ("see Figure 3").
- Always include the appendix. Reproducibility is non-negotiable.
- When `phase1-profile.json` carries a valid `lineage` block the ERD is mandatory — produce it with `python scripts/_erd.py logs/phase1-profile.json` and embed its stdout verbatim. "Verbatim" = the **entire stdout** as one block: Mermaid *with* every per-entity attribute block, the `**Source tables**` legend, and the grain note. Dropping the attribute blocks, trimming to edges-only, or rewording the legend is a *divergent ERD* and counts as inventing one. Never hand-write or invent an ERD, and never emit one when `lineage` is null.
- The ERD must have exactly `len(source_tables)` entities and `len(relationships)` edges and must never reference `lineage.final_table`. `scripts/_erd.py` enforces this; if its output violates it, that is a renderer bug — fix the script, do not patch the Mermaid by hand.
- The schema table is exhaustive. Listing all columns of the final table is non-negotiable; never truncate it.
- When `logs/phase8-mlprep.json` exists, the **Feature Engineering & ML-Prep** section is mandatory and goes between Key Insights and Recommendations; when the log is absent, **omit the heading entirely** — no empty section (same discipline as the ERD rule above). Every claim in the section must come from a field in `phase8-mlprep.json`, its `feature_engineering` sub-log (`phase8-feature-eng.json`), its `feature_selection` sub-log (`phase8-feature-select.json`), or the feature contract — never paraphrase or invent transforms. Drive the `### Feature Engineering` subsection from the FE sub-log's `fired[]` / `skipped[]` and the `### Feature Selection` subsection from the FS sub-log's `drop[]` / `summary`: if a catalog family produced nothing (no qualifying inputs, or gated off), print the `skipped[]` reason explicitly rather than implying it ran; if selection recommended no cuts, say so rather than omitting the subsection.
