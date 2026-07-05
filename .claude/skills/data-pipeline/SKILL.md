---
name: data-pipeline
description: End-to-end data analysis orchestration. Use when the user has a dataset (CSV/Excel/JSON/Parquet) and wants profiling, quality assessment, cleaning, EDA, insights, charts, a written report, or ML-ready output. Triggers on /run, /profile, /quality, /clean, /eda, /insights, /viz, /report, /mlprep, or any natural-language request to "analyze this dataset", "clean and explore", or "build me a report from this data".
---

# Data Pipeline Skill

You orchestrate a multi-phase data analysis pipeline. The read-only specialists (Phase 1 Discovery & Profiling, Phase 2 Data Quality Assessment, Phase 4 EDA, Phase 5 Insight Extraction, plus the two Phase 8 recommenders `feature-engineering-agent` and `feature-selection-agent`) are **sub-agents** in `.claude/agents/` — their `tools:` frontmatter withholds Write/Edit so they cannot mutate data. The rest are **skills** in `.claude/skills/` (each in its own `<name>/SKILL.md`). Your job is to route work to the right specialist, pass context between phases, request user confirmation at decision points, and produce a final report.

## When to use this skill

Invoke when:
- The user provides or references a dataset file (CSV, XLSX, JSON, JSONL, Parquet, Feather).
- The user invokes any pipeline slash command (`/run`, `/profile`, `/quality`, `/clean`, `/eda`, `/insights`, `/viz`, `/report`, `/mlprep`).
- The user asks to "analyze", "explore", "clean", "summarize", or "build a report from" data.
- The user asks for one of the standalone add-ons: `/pdf-report`, `/compare`, `/anomaly`, `/corr-deep`, `/validate-schema`, `/time-forecast`, `/narrative`, `/lint-data`, `/eda-notebook`.

Do not invoke for: ML model training, data pipeline scheduling, ETL infrastructure work, or general-purpose pandas questions unattached to a specific dataset.

## Phase map

| Phase | Specialist | Type | Mutates data? |
|---|---|---|---|
| 1. Discovery & Profiling | `profiler-quality-agent` (scope: profile) | agent | No |
| 2. Quality Assessment | `profiler-quality-agent` (scope: quality) | agent | No |
| 3. Cleaning | `data-cleaning` | skill | **Yes** (snapshot first) |
| 4. EDA | `eda-insight-agent` (scope: eda) | agent | No |
| 5. Insight Extraction | `eda-insight-agent` (scope: insights) | agent | No |

The four read-only phases are served by **two merged agents**: `profiler-quality-agent` (Phases 1+2, one dataset load) and `eda-insight-agent` (Phases 4+5). A full `/run` passes `scope: profile+quality` then `scope: eda+insights`, cold-starting two read-only agents instead of four; standalone commands narrow the scope. Each agent still writes its two separate phase logs.
| 6. Visualization | `viz` | skill | No |
| 7. Report Generation | `report` | skill | No |
| 8a. Feature Engineering (recommend) | `feature-engineering-agent` | agent | No (writes plan only) |
| 8b. Feature Selection (recommend) | `feature-selection-agent` | agent | No (writes recommendation only) |
| 8c. ML Prep (optional) | `ml-prep` | skill | **Yes** (snapshot first) |
| Coordination | `orchestrator` | skill | n/a |
| PDF rendering | `pdf-renderer` | skill | n/a |

Phase 8 (ML-Ready Formatting) is itself three steps: two read-only recommender agents (8a `feature-engineering-agent` → plan, 8b `feature-selection-agent` → keep/drop recommendation) feed the single mutating skill (8c `ml-prep`), which builds the planned columns, applies the recommended drops, and owns the snapshot + `features.json` replay contract.

## Orchestration contract

When the user runs `/run` (full pipeline):

1. **Resolve the dataset.** Confirm a file is loaded — check the active config in `configs/active-config.yaml` (falls back to `configs/default-config.yaml`). If none, ask the user for a path.
2. **Phases 1+2 (Discovery & Profiling, Data Quality Assessment).** Invoke `profiler-quality-agent` with `scope: profile+quality`. It loads the dataset once and writes both `logs/phase1-profile.json` and `logs/phase2-quality.json` itself; record the session.log/status entries for each.
3. **Phase 3 (Data Cleaning).** Invoke `data-cleaning` with the issue list from Phase 2. **Snapshot first** to `data/snapshots/<dataset>/pre-phase3-<timestamp>.parquet` (the per-dataset default below; flat `data/snapshots/<dataset>-pre-phase3-<timestamp>.parquet` only when `per_dataset_folder: false`). The agent proposes a strategy; pause and ask the user to approve unless `--auto` was passed. Apply, re-run quality checks, persist `logs/phase3-cleaning.json`.
4. **Phases 4+5 (EDA, Insight Extraction).** Invoke `eda-insight-agent` with `scope: eda+insights` on the cleaned dataset. It runs the analysis and ranks insights from the same numbers, writing both `logs/phase4-eda.json` and `logs/phase5-insights.json` itself.
5. **Phase 6 (Visualization).** Invoke `viz` with the ranked insights. Charts go to `charts/<phase>/<id>.png`.
6. **Phase 7 (Report Generation).** Invoke `report`. Output goes to `reports/<dataset>-<timestamp>.<format>`.
7. **Phase 8 (ML-Ready Formatting).** Skip unless the user passed `--with-ml-prep`. If included, run the two read-only recommenders first — `feature-engineering-agent` (writes `logs/phase8-feature-eng.json`) then `feature-selection-agent` (writes `logs/phase8-feature-select.json`) — then `ml-prep`, which snapshots first and is the only mutator (builds the planned columns, applies the recommended drops).

**Lineage sidecar.** The standard pipeline consumes one flat file and has no join phase, so when a `build_*`/`clean_*` pre-work script flattens several source tables into `data/input/<name>.parquet` it writes `data/input/<name>.lineage.json` beside it (via `scripts/_lineage.py`). Phase 1 (`profile_dataset.py`) is the only stage that still sees the pre-flattened origin: it embeds the sidecar as the `lineage` block of `logs/phase1-profile.json` and sets `dataset.multi_table`. Phase 7 reads that block to render the ERD. No sidecar → single-source → `lineage: null`, no ERD. The sidecar is provenance metadata, not a dataset — the snapshot guard ignores it and originals stay immutable.

**Dataset-name token.** `<dataset>` in any output path is the stem of the input file (e.g., `data/input/sales_2024.csv` → `sales_2024`). Lowercase, replace spaces with `_`. This applies to snapshots, cleaned outputs, ML-ready outputs, reports, and PDFs — but not to internal phase logs (`logs/phase<N>-*.json`), which stay dataset-agnostic.

**Per-dataset wrapping.** When `output.per_dataset_folder: true` (the default in `configs/default-config.yaml`), every output root is wrapped in `<dataset>/`:

| Default (flat) | Wrapped (per-dataset) |
|---|---|
| `data/output/<dataset>.parquet` | `data/output/<dataset>/<dataset>.parquet` |
| `data/snapshots/<dataset>-pre-phase<N>-<ts>.parquet` | `data/snapshots/<dataset>/pre-phase<N>-<ts>.parquet` |
| `charts/phase<N>/<id>.png` | `charts/<dataset>/phase<N>/<id>.png` |
| `reports/<dataset>-<ts>.<fmt>` | `reports/<dataset>/<dataset>-<ts>.<fmt>` |
| `notebooks/<dataset>-eda-<ts>.ipynb` | `notebooks/<dataset>/<dataset>-eda-<ts>.ipynb` |
| `exports/<dataset>-<ts>.zip` | `exports/<dataset>/<dataset>-<ts>.zip` |

`logs/` stays flat — session.log and phase JSONs are dataset-agnostic. Create the wrapping folder lazily on first write.

If the user invokes a single-phase command (e.g., `/eda`), skip directly to that phase using the most recent persisted state from earlier phases. If a prerequisite phase has not run, run it first and inform the user.

## Decision points (always pause)

- **Before applying cleaning fixes** (Phase 3 — Data Cleaning), unless `--auto`.
- **Before ML prep** (Phase 8 — ML-Ready Formatting), always.
- **When `/rollback` is invoked.** Confirm which snapshot is being restored.
- **When `/config set` changes a transform-relevant key** (e.g., outlier threshold) mid-pipeline.

## Snapshots & rollback

- Snapshot path (per-dataset default): `data/snapshots/<dataset>/pre-phase<N>-<ISO-timestamp>.parquet`. Flat form `data/snapshots/<dataset>-pre-phase<N>-<ISO-timestamp>.parquet` applies only when `output.per_dataset_folder: false`. The `snapshot_guard` hook recognizes only the per-dataset directory.
- Always snapshot before any phase that mutates the dataset.
- `/rollback` restores the latest snapshot. `/rollback --step 2` restores the snapshot taken before Phase 2 (Data Quality Assessment).
- After rollback, mark all subsequent phases as invalidated in `logs/status.json`.

## Logging

Every agent appends to `logs/session.log` with:

```
<ISO-timestamp> <agent-name> <action> <input-summary> <output-path>
```

Phase-level structured outputs live in `logs/phase<N>-<phase>.json`.

## Configuration

`configs/default-config.yaml` defines defaults. Session overrides go into `configs/active-config.yaml` (created on first `/config set`, deleted on `/config reset`). Read both, with active overriding default.

Designations:
- `target_column` — set by `/set-target`
- `id_column` — set by `/set-id`, excluded from analysis
- `date_column` — set by `/set-date`, used by time-series phases

## References (load on demand)

Look in `references/` for methodology details. Load only the file relevant to the current phase to keep context lean:

- `references/data-quality-methods.md` — MCAR/MAR/MNAR, IQR, Z-score, Isolation Forest decision rules.
- `references/eda-techniques.md` — distribution tests, correlation method choice, multivariate analysis playbook.
- `references/visualization-guide.md` — chart-type-by-insight-type lookup.
- `references/ml-prep-checklist.md` — encoding, scaling, leakage detection.
- `references/report-structure.md` — section ordering and tone.

## Assets

Templates and configs live in `assets/`. Prefer adapting these over generating from scratch:

- `assets/report-template.md` — the canonical report skeleton.
- `assets/pdf-theme.css` — PDF rendering theme.
- `assets/default-config.yaml` — copied to `configs/` on first run.
- `assets/schema-example.json` — example schema contract for `/validate-schema`.

## Scripts

These scripts live in this skill's own `scripts/` directory — i.e.
`.claude/skills/data-pipeline/scripts/` when invoked from the repo root. They
are **the single canonical home** for the pipeline phase scripts; do not copy
them into the repo-root `scripts/` (that directory is for repo-level tooling
only). They are invoked by agents, not by the user directly:

- `scripts/profile_dataset.py` — Phase 1 (Discovery & Profiling).
- `scripts/quality_check.py` — Phase 2 (Data Quality Assessment).
- `scripts/clean_apply.py` — Phase 3 (Data Cleaning) execution.
- `scripts/eda_run.py` — Phase 4 (EDA — Exploratory Data Analysis).
- `scripts/eda_notebook.py` — optional `/eda-notebook` add-on; emits an editable EDA `.ipynb`.
- `scripts/render_pdf.py` — `pdf-renderer`'s entry point.
- `scripts/io_utils.py` — shared `load_table()` used by every phase script so
  all phases accept the same file formats. Not invoked directly.

## Hard rules

1. Never mutate `data/input/` files. Originals are immutable.
2. Always snapshot before Phase 3 (Data Cleaning) and Phase 8 (ML-Ready Formatting).
3. Do not invent insights. If a phase finds nothing notable, say so.
4. Do not skip the user-confirmation pause for cleaning unless `--auto` was passed.
5. Charts go to `charts/`. Reports go to `reports/`. Logs go to `logs/`. Cleaned/ML-ready outputs go to `data/output/`.
