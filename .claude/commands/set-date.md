---
description: Designate a column as the primary datetime axis.
argument-hint: <column>
---

Set `date_column` to $ARGUMENTS in `configs/active-config.yaml`. Enables time-based EDA pass and `/time-forecast`.

Validates the column parses as datetime; if not, attempts a format guess and asks the user to confirm.
