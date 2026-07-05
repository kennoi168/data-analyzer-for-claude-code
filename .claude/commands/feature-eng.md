---
description: Phase 8 (ML-Ready Formatting) — preview the engineered-feature plan. Read-only; ml-prep builds the columns.
---

Invoke the `feature-engineering-agent` on the current dataset (the cleaned state if cleaning has run, else the original).

It computes the engineered-feature catalog — Tier A on by default, Tier B per `configs/active-config.yaml#feature_eng` — and writes a **plan** to `logs/phase8-feature-eng.json`: one `fired[]` record per feature with replay-sufficient `params` and a `leakage_risk` tier, plus `skipped[]` for every family that did not fire (with a reason). It does **not** build columns and does **not** snapshot — `ml-prep` builds the planned columns at Phase 8.

Print the Tier A / Tier B summary: per-family column counts, an example name each, and what was skipped (and why). End by noting the plan path and that `/mlprep` applies it.
