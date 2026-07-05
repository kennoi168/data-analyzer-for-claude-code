---
description: Show or update pipeline configuration.
argument-hint: show | set <key> <value> | reset
---

Operate on `configs/active-config.yaml` (overrides) and `configs/default-config.yaml` (base).

Subcommands (parse from $ARGUMENTS):
- `show` — print effective config (defaults merged with overrides).
- `set <key> <value>` — write/update an override in active-config.yaml. Use dotted keys (e.g., `outlier.contamination 0.03`).
- `reset` — delete `configs/active-config.yaml` to clear all overrides for the session.
