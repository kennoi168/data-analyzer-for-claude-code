---
description: Brief statistical summary for one column.
argument-hint: <column>
---

For column $ARGUMENTS, print:
- dtype
- count, n_unique, % missing
- numeric: 5-number summary, skew, top/bottom outliers
- categorical: top-10 values with counts
- datetime: range, gaps, frequency

Read from `logs/phase1-profile.json` if available; else compute on the fly.
