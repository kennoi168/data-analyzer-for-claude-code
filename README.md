# Data Analyzer

A multi-agent Claude Code project that takes a raw dataset from ingestion through profiling, quality assessment, cleaning, EDA, insight extraction, visualization, reporting, and (optionally) ML-ready formatting.

## What you get

- A `data-pipeline` orchestration skill that drives the end-to-end workflow.
- Ten phase specialists: the read-only phases (1, 2, 4, 5) are sub-agents in `.claude/agents/` (Write/Edit withheld by their `tools:` frontmatter); the rest are skills in `.claude/skills/`.
- Slash commands for every phase plus standalone add-ons (anomaly detection, deep correlation, schema validation, time-series forecasting, narrative summaries, fast pre-pipeline lint).
- A `data/` working tree with snapshots for safe rollback, plus auto-generated `reports/`, `charts/`, and `logs/`.

## Quick start

This repository is pre-configured and cleaned specifically for the **Telco Customer Churn** dataset.

1. Open this folder in Claude Code.
2. Run `/load data/input/WA_Fn-UseC_-Telco-Customer-Churn.csv` to register the dataset.
3. Run `/run` for the full pipeline, or select a specific phase command: `/profile`, `/quality`, `/clean`, `/eda`, `/insights`, `/viz`, `/report`, `/mlprep`.

## Pipeline at a glance

| Phase | Specialist | Purpose |
|---|---|---|
| 1 | `profiler-quality-agent` (scope: profile) | Discovery & profiling (read-only) |
| 2 | `profiler-quality-agent` (scope: quality) | Detect quality issues (read-only) |
| 3 | `data-cleaning` | Apply fixes with confirmation |
| 4 | `eda-insight-agent` (scope: eda) | Statistical analysis |
| 5 | `eda-insight-agent` (scope: insights) | Interpret findings |
| 6 | `viz` | Generate charts |
| 7 | `report` | Assemble report |
| 8 | `ml-prep` | Optional ML-ready output |
| — | `orchestrator` | Routes between phases, handles confirmations & rollback |
| — | `pdf-renderer` | Decorated PDF output |

> The four read-only phases run as **two merged agents** — `profiler-quality-agent` (1+2) and `eda-insight-agent` (4+5) — each loading the dataset once, so a full `/run` cold-starts two read-only agents instead of four. Both still emit their two separate phase logs; a `scope:` arg runs only one half for standalone `/profile`, `/quality`, `/eda`, `/insights`.

## Project layout

```
data-analyzer/
├── README.md                          this file
├── CLAUDE.md                          instructions Claude reads on every session
├── .claude/
│   ├── agents/                        read-only phase specialists 1, 2, 4, 5 (Write/Edit withheld)
│   ├── skills/
│   │   ├── data-pipeline/             the main orchestration skill (SKILL.md + assets/refs/scripts)
│   │   └── <phase>-agent/             phase specialists 3, 6, 7, 8 + orchestrator + pdf-renderer (SKILL.md each)
│   └── commands/                      slash commands for every phase + add-ons
├── configs/                           pipeline configuration (YAML)
├── schemas/                           schema contracts for /validate-schema
├── data/
│   ├── input/                         raw datasets you drop in
│   ├── snapshots/                     pre-transform snapshots (rollback)
│   └── output/                        cleaned / ML-ready outputs
├── reports/                           generated reports (md, html, pdf, ipynb)
├── charts/                            generated visualizations
└── logs/                              session activity logs
```

## Design principles

- **Read-only by default.** Phases 1, 2, 4, 5 do not mutate data. Phases 3 and 8 do, and always snapshot first.
- **Confirm before changing.** The cleaning agent proposes a strategy; the orchestrator asks before applying.
- **Rollback is one command.** `/rollback` restores the most recent snapshot. `/rollback --step 2` restores a specific phase.
- **Idempotent.** Re-running any phase with the same inputs and config produces the same outputs.
- **Config-driven.** `configs/default-config.yaml` controls thresholds and defaults; override per session with `/config set`.

## Slash commands

See [`.claude/commands/`](./.claude/commands/) for the complete list. The tables in `PIPELINE.md` group them by purpose.

## Where to look next

- [`PIPELINE.md`](./PIPELINE.md) — the full spec (phases, specialists, commands, design principles).
- [`.claude/skills/data-pipeline/SKILL.md`](./.claude/skills/data-pipeline/SKILL.md) — the main orchestrator skill.
- [`.claude/skills/data-pipeline/references/`](./.claude/skills/data-pipeline/references/) — methodology references each specialist loads on demand.
