---
description: Auto-generated plain-English summary — no charts, no tables, just prose.
argument-hint: [--format email|memo|brief] [--audience executive|analyst|general]
---

Synthesize outputs from `logs/phase4-eda.json` and `logs/phase5-insights.json` into 3–5 paragraphs of prose suitable for non-technical readers.

Format options:
- `email` — opening / body / sign-off shape, suitable for sending.
- `memo` — executive memo style with date / from / to / re: header.
- `brief` (default) — standalone paragraphs.

Audience options shape vocabulary and depth: `executive` (decision-focused), `analyst` (more numeric specifics), `general` (plain English, minimal jargon).

Save to `reports/<dataset>-narrative-<ISO-timestamp>.md` (where `<dataset>` is the input file's stem).
