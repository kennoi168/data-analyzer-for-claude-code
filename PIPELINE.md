# Data Analyzer — Agent Architecture Spec

A multi-agent orchestration system for end-to-end data analysis: from raw ingestion to polished reporting and ML-ready output.

---

## Table of Contents

- [Phase 1 — Discovery & Profiling](#phase-1--discovery--profiling)
- [Phase 2 — Data Quality Assessment](#phase-2--data-quality-assessment)
- [Phase 3 — Data Cleaning](#phase-3--data-cleaning)
- [Phase 4 — EDA (Exploratory Data Analysis)](#phase-4--eda-exploratory-data-analysis)
- [Phase 5 — Insight Extraction](#phase-5--insight-extraction)
- [Phase 6 — Visualization](#phase-6--visualization)
- [Phase 7 — Report Generation](#phase-7--report-generation)
- [Phase 8 (Optional) — ML-Ready Formatting](#phase-8-optional--ml-ready-formatting)
- [Orchestration Layer](#orchestration-layer)
- [Slash Commands](#slash-commands)
- [Optional Add-On Functions](#optional-add-on-functions)

---

## Phase 1 — Discovery & Profiling

**Steps:**

1. Accept dataset in any supported format (CSV, Excel, JSON, Parquet, etc.) and verify it can be read
2. Run basic data profiling — shape, dtypes, memory usage, sample rows
3. Summarize schema and per-column metadata
4. Identify data type category (tabular, time-series, text, mixed)

**Subagent:** [`profiler-quality-agent`](./.claude/agents/profiler-quality-agent.md) (scope: profile) — merged agent also covering Phase 2

- Responsibility: Explore the dataset's structure only — no modifications to data
- Output: Profile report (schema, types, sample rows, basic stats)

---

## Phase 2 — Data Quality Assessment

**Steps:**

1. Check missing values (count, %, pattern — MCAR / MAR / MNAR)
2. Check duplicates (exact and fuzzy matches)
3. Check outliers (IQR, Z-score, Isolation Forest)
4. Check data inconsistency (format mismatch, encoding issues, whitespace, case variations)
5. Check data integrity (foreign key validity, value ranges, business rules)
6. Generate a data quality scorecard

**Subagent:** [`profiler-quality-agent`](./.claude/agents/profiler-quality-agent.md) (scope: quality) — same merged agent as Phase 1, reusing the single dataset load

- Responsibility: Detect and report data quality issues only — no modifications
- Output: Quality report + issue list with severity levels

---

## Phase 3 — Data Cleaning

**Steps:**

1. Receive issue list from the quality agent
2. Propose a remediation strategy per issue (impute / drop / transform)
3. Request user confirmation before applying changes (or fall back to default policy)
4. Execute cleaning according to the approved strategy
5. Validate post-cleaning state (re-run quality checks)
6. Write a cleaning log (what changed, before/after snapshots)

**Skill:** [`data-cleaning`](./.claude/skills/data-cleaning/SKILL.md)

- Responsibility: Apply data fixes according to a defined strategy
- Output: Cleaned dataset + cleaning log

---

## Phase 4 — EDA (Exploratory Data Analysis)

**Steps:**

1. Univariate analysis — distribution of each feature
2. Bivariate analysis — pairwise relationships (correlation, crosstabs)
3. Multivariate analysis — interactions and groupings
4. Target analysis (if applicable) — class balance, target vs. feature relationships
5. Time-based analysis (if time-series) — trend, seasonality, stationarity
6. Segment analysis — breakdown by group or category

**Subagent:** [`eda-insight-agent`](./.claude/agents/eda-insight-agent.md) (scope: eda) — merged agent also covering Phase 5

- Responsibility: Statistical analysis and pattern summarization
- Output: EDA findings in structured format (numerical results, summary tables)

---

## Phase 5 — Insight Extraction

**Steps:**

1. Receive findings from the EDA agent
2. Rank insights by priority (impact, surprise factor, actionability)
3. Formulate and test hypotheses where possible
4. Identify key drivers and important features
5. Flag anomalies and noteworthy patterns
6. Compose a narrative — "the story the data is telling"

**Subagent:** [`eda-insight-agent`](./.claude/agents/eda-insight-agent.md) (scope: insights) — same merged agent as Phase 4, ranking insights from the EDA numbers it just produced

- Responsibility: Interpret results in business or domain terms — no new calculations
- Output: Ranked insights + supporting evidence

---

## Phase 6 — Visualization

**Steps:**

1. Select chart types appropriate to each insight (bar, line, heatmap, scatter, box, etc.)
2. Define meaningful colors, labels, and titles
3. Generate visualizations (static via matplotlib/seaborn, or interactive via plotly)
4. Group charts by category (overview, quality, distribution, relationships, insights)
5. Export in the appropriate format

**Skill:** [`viz`](./.claude/skills/viz/SKILL.md)

- Responsibility: Produce visual artifacts from ranked insights
- Output: Chart set with captions

---

## Phase 7 — Report Generation

**Steps:**

1. Aggregate output from all phases
2. Structure the report: Executive Summary → Data Overview → Quality → EDA → Key Insights → Recommendations
3. Embed visualizations with narrative text
4. Render into the target format (Markdown, HTML, PDF, Jupyter Notebook)
5. Attach appendix (cleaning log, methodology notes)

**Skill:** [`report`](./.claude/skills/report/SKILL.md)

- Responsibility: Assemble the final deliverable
- Output: Report file in the requested format

---

## Phase 8 (Optional) — ML-Ready Formatting

**Steps:**

1. Drop excluded columns (e.g. ID, constant columns)
2. Build engineered features (compiled from the `feature-engineering-agent` plan)
3. Apply feature selection (from the `feature-selection-agent` keep/drop recommendation)
4. Encode categoricals (one-hot, target, or frequency encoding)
5. Scale/normalize numerical features (StandardScaler, MinMaxScaler, RobustScaler)
6. Handle skewness (log1p, Yeo-Johnson)
7. Leakage detection (correlation check vs target)
8. Save in ML-ready format (Parquet, Feather) — _no train/test split at this stage_
9. Generate a replay-sufficient feature dictionary (`features.json`)

**Skill:** [`ml-prep`](./.claude/skills/ml-prep/SKILL.md)

- Responsibility: Transform the dataset into a form ready for model training (no splitting)
- Output: ML-ready dataset + feature schema / replay contract


---

## Orchestration Layer

**Skill:** [`orchestrator`](./.claude/skills/orchestrator/SKILL.md) — main controller

**Responsibilities:**

- Accept user requests and parse intent
- Plan the agent execution sequence
- Pass context and outputs between agents
- Request user confirmation at key decision points (e.g., cleaning strategy, ML prep opt-in)
- Handle errors and rollback on failure

**Design Principles:**

| Principle | Implementation |
|---|---|
| **Logging** | Every agent writes a structured log of its actions for reproducibility |
| **Fail-safe** | Data snapshots are stored before each transformation to enable rollback |
| **Config-driven** | User overrides are applied via a config file — no agent code changes required |
| **Idempotency** | Re-running any phase with the same inputs produces the same outputs |

---

## Slash Commands

Quick commands available at any point in a session.

### Core Pipeline Commands

| Command | Description |
|---|---|
| `/run` | Run the full pipeline end-to-end with default settings |
| `/run --phases 1,2,3` | Run selected phases only |
| `/profile` | Run Phase 1 (discovery & profiling) only |
| `/quality` | Run Phase 2 (quality assessment) only |
| `/clean` | Run Phase 3 (cleaning) with interactive confirmation |
| `/clean --auto` | Run Phase 3 silently using default cleaning policy |
| `/eda` | Run Phase 4 (exploratory data analysis) only |
| `/insights` | Run Phase 5 (insight extraction) only |
| `/viz` | Run Phase 6 (visualization) only |
| `/report` | Run Phase 7 and generate report in default format |
| `/report --format pdf` | Generate report as PDF (also: `md`, `html`, `notebook`) |
| `/mlprep` | Run Phase 8 (ML-ready formatting) |

### Data Commands

| Command | Description |
|---|---|
| `/load <path>` | Load or reload a dataset from the given file path |
| `/reload` | Reload the current dataset from disk |
| `/snapshot` | Manually save a snapshot of the current dataset state |
| `/rollback` | Restore the most recent pre-transformation snapshot |
| `/rollback --step 2` | Restore to the snapshot taken before a specific phase |
| `/diff` | Show a before/after comparison of the most recent transformation |
| `/schema` | Display current column names, types, and nullability |
| `/sample [n]` | Display `n` sample rows (default: 10) |

### Config & Control Commands

| Command | Description |
|---|---|
| `/config show` | Display the active configuration |
| `/config set <key> <value>` | Override a specific config value for this session |
| `/config reset` | Reset all config overrides to defaults |
| `/set-target <column>` | Designate a column as the ML target variable |
| `/set-id <column>` | Designate a column as the row identifier (excluded from analysis) |
| `/set-date <column>` | Designate a column as the primary datetime axis |
| `/skip <phase>` | Skip a phase in the next `/run` execution |

### Inspection & Debug Commands

| Command | Description |
|---|---|
| `/log` | Show the full session activity log |
| `/log --agent eda` | Show log entries from a specific agent only |
| `/status` | Show current pipeline state (which phases have completed) |
| `/errors` | List any errors or warnings from the current session |
| `/explain <column>` | Generate a brief statistical summary for one column |
| `/why <insight_id>` | Show the evidence behind a specific insight |

### Output Commands

| Command | Description |
|---|---|
| `/export-data` | Export the current (cleaned) dataset to the output directory |
| `/export-charts` | Export all generated charts as PNG/SVG files |
| `/export-log` | Export the session log as a text file |
| `/export-all` | Export dataset, charts, log, and report in one operation |
| `/pdf-report` | Convert the Markdown report to a decorated PDF |
| `/share` | Generate a shareable summary (single HTML file, self-contained) |

---

## Optional Add-On Functions

Functions outside the core pipeline that can be invoked independently.

### `/pdf-report` — Decorated PDF Report

Converts a Markdown report file into a polished, presentation-ready PDF by embedding all charts and applying visual formatting.

- Reads the existing `.md` report generated by the report agent
- Injects all matching chart images at the appropriate sections
- Applies a clean typographic layout (cover page, table of contents, page numbers, headers/footers)
- Outputs a single-file PDF ready for stakeholder distribution

**Skill:** [`pdf-renderer`](./.claude/skills/pdf-renderer/SKILL.md)

### `/compare <dataset_a> <dataset_b>` — Dataset Comparison

Schema diff, statistical drift per column, row count delta, top changed columns. Output: comparison report with drift scores.

### `/anomaly` — Standalone Anomaly Detection

Multiple methods (Isolation Forest, LOF, DBSCAN, autoencoder), confidence scores, SHAP-based explanations, optional row tagging.

### `/corr-deep` — Deep Correlation Analysis

Pearson, Spearman, Kendall, Cramér's V, point-biserial, mutual information. Full heatmap with significance markers.

### `/validate-schema <schema_file>` — Schema Contract Validation

Validates against Great Expectations, Pandera, or custom JSON schema. Reports pass/fail expectations. CI-gate ready with `--strict`.

### `/time-forecast` — Time-Series Forecasting Preview

Auto-selects Prophet, ARIMA, or exponential smoothing. Forecast chart with confidence intervals. Flags structural breaks.

> Requires `/set-date` and `/set-target` first.

### `/narrative` — Auto-Generated Plain-English Summary

Synthesizes insight and EDA outputs into a 3–5 paragraph prose summary. Email or executive-memo formats.

### `/lint-data` — Lightweight Data Linting (Pre-Pipeline Check)

Fast pre-pipeline check: encoding, delimiter, header presence, row uniformity, empty columns, suspicious cardinality, string-stored dates. Pass/warn/fail verdict.
