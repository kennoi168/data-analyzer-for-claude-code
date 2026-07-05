---
description: Phase 2 — Data Quality Assessment. Read-only scorecard + issue list.
---

Invoke the `profiler-quality-agent` with `scope: quality`. (The agent profiles internally for the stats it needs, so a missing `logs/phase1-profile.json` is fine — it will compute them; it writes only `logs/phase2-quality.json` in this scope.)

Persist output to `logs/phase2-quality.json` and print the scorecard + top issues.
