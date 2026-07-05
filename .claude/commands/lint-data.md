---
description: Fast pre-pipeline lint — encoding, delimiter, header, row uniformity, empty columns, suspicious cardinality, string-stored dates.
---

Zero-config check that completes in seconds. No agent invocation needed — run inline.

Check the loaded dataset (or the path the user passes) for:
- File encoding and delimiter detection
- Presence of a header row
- Uniform row length
- Empty or all-null columns
- Suspiciously high cardinality in columns expected to be categorical
- Date columns stored as strings

Output: pass / warn / fail verdict with a checklist. Make no changes.
