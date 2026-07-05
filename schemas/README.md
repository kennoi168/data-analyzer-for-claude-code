# schemas/

Schema contracts for `/validate-schema`.

Drop a schema file here (JSON, Pandera, or Great Expectations) and reference it:

```
/validate-schema schemas/customer-records.json
/validate-schema schemas/customer-records.json --strict
```

See `.claude/skills/data-pipeline/assets/schema-example.json` for the supported JSON shape.

## Generating schemas from existing data

Use `scripts/generate_schema.py` to introspect a cleaned parquet/CSV and emit a schema contract:

```
python scripts/generate_schema.py <input.parquet> <output.json> --strictness full
```

Strictness levels: `types` (types + nullability), `ranges` (+ min/max + enums), `full` (+ regex + unique + cross-column rule stubs).


