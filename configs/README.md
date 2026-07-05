# configs/

Pipeline configuration.

- `default-config.yaml` — project-wide defaults. Source of truth.
- `active-config.yaml` — session overrides (created on first `/config set`, deleted on `/config reset`).

Effective config = `default-config.yaml` merged with `active-config.yaml` (active wins on conflicting keys).

Inspect with `/config show`. Update with `/config set <dotted.key> <value>`.
