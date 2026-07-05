---
description: Phase 1 — Discovery & Profiling. Read-only structural overview of the loaded dataset.
---

Invoke the `profiler-quality-agent` with `scope: profile` on the currently loaded dataset.

If no dataset is loaded, ask the user for a path first (`/load <path>`).

Persist output to `logs/phase1-profile.json` and print a concise summary to the user.
