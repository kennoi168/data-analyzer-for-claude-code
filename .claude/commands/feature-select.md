---
description: Phase 8 (ML-Ready Formatting) — preview the feature keep/drop recommendation. Read-only; ml-prep applies the drops.
---

Invoke the `feature-selection-agent` on the current dataset (the cleaned state if cleaning has run, else the original).

It reads the feature-engineering plan (`logs/phase8-feature-eng.json`) if present and reconstructs the engineered candidates in-memory, then scores the candidate space (original + engineered) on five criteria: low-variance / near-constant, redundancy (correlation / VIF), model importance, mutual information with the target, and the `configs/active-config.yaml#feature_select` `domain_keep` / `domain_drop` column-meaning overrides (which win over scores). It reuses MI/VIF already in `logs/phase4-eda.json` rather than recomputing.

It writes a **recommendation** to `logs/phase8-feature-select.json` (`keep[]` / `drop[]`, each drop carrying its triggering `criteria`, evidence, and a plain-language rationale). It does **not** drop columns and does **not** snapshot — `ml-prep` applies the drops at Phase 8 after confirmation.

Print the keep/drop counts, drops grouped by reason, and any columns protected by `domain_keep`. If nothing qualifies for dropping, say so plainly. End by noting the recommendation path and that `/mlprep` applies it.
