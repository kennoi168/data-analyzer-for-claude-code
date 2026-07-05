---
description: Phase 5 (Insight Extraction) — translate EDA numbers into ranked, business-meaningful insights.
---

Invoke the `eda-insight-agent` with `scope: insights`, reading the EDA findings from `logs/phase4-eda.json`. (If EDA has not run, the agent runs the EDA pass first, then extracts insights; it writes only `logs/phase5-insights.json` in this scope.)

Persist output to `logs/phase5-insights.json` and print the ranked insight list + narrative.
