---
description: Validate the current dataset against a predefined schema contract.
argument-hint: <schema_file> [--strict]
---

Load the schema from $ARGUMENTS (JSON, Pandera, or Great Expectations format — auto-detect by extension/content).

Check:
- Column types
- Value ranges
- Nullability constraints
- Regex patterns (string columns)

Output: pass/fail per expectation, summary count.

`--strict` makes any failure return a non-zero status (suitable as a CI gate).

Save report to `reports/<dataset>-schema-validation-<ISO-timestamp>.md` (where `<dataset>` is the input file's stem).
