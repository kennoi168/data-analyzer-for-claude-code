"""Emit a lineage sidecar next to a derived multi-table dataset.

CUSTOM PRE-WORK helper. The standard pipeline consumes a single flat file and
has no join/aggregation phase, so once a `build_*`/`clean_*` script flattens
several source tables into `data/input/<name>.parquet` the provenance is lost —
Phase 1 (Discovery & Profiling) just sees a wide table. This writes `<name>.lineage.json` beside the
output so the profiler can embed it into `logs/phase1-profile.json` and the
report can render an Entity-Relationship Diagram.

Convention: the sidecar lives next to the dataset and shares its stem
(`football_match.parquet` -> `football_match.lineage.json`). One sidecar per
derived dataset; absence simply means "single-source, no ERD".

Standalone build scripts run as `python scripts/build_*.py` from the repo root,
so `scripts/` is sys.path[0] and `from _lineage import write_lineage` resolves
without any package install (same pattern as io_utils in the skill scripts).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

LINEAGE_VERSION = 1

# parent ||--o{ child  is the only shape the report needs; the rest are
# accepted so the sidecar stays honest if a future build script differs.
_CARDINALITIES = {"one-to-many", "many-to-one", "one-to-one", "many-to-many"}


def _check_tables(source_tables: list[dict]) -> list[dict]:
    if len(source_tables) < 2:
        raise ValueError(
            f"lineage needs >= 2 source tables (got {len(source_tables)}); "
            "a single-source dataset must not emit a sidecar"
        )
    seen: set[str] = set()
    out: list[dict] = []
    for t in source_tables:
        name = str(t["name"]).strip()
        if not name:
            raise ValueError("source table with empty name")
        if name in seen:
            raise ValueError(f"duplicate source table {name!r}")
        seen.add(name)
        rec = {"name": name, "role": t.get("role", "table")}
        if t.get("note"):
            rec["note"] = str(t["note"])
        out.append(rec)
    return out


def _check_rels(relationships: list[dict], names: set[str]) -> list[dict]:
    out: list[dict] = []
    for r in relationships:
        parent, child = str(r["parent"]), str(r["child"])
        for side in (parent, child):
            if side not in names:
                raise ValueError(
                    f"relationship references {side!r} which is not a "
                    f"declared source table {sorted(names)}"
                )
        card = r.get("cardinality", "one-to-many")
        if card not in _CARDINALITIES:
            raise ValueError(
                f"cardinality {card!r} not in {sorted(_CARDINALITIES)}"
            )
        rec = {"parent": parent, "child": child,
               "key": str(r["key"]), "cardinality": card}
        if r.get("label"):
            rec["label"] = str(r["label"])
        if r.get("aggregated"):
            # child was rolled up to one row per key before the join, so the
            # final table keeps the parent's grain — the report should say so.
            rec["aggregated"] = True
        out.append(rec)
    return out


def write_lineage(
    output_path: str | Path,
    *,
    final_table: str,
    build_script: str,
    source_tables: list[dict],
    relationships: list[dict],
) -> Path:
    """Write `<output stem>.lineage.json` next to `output_path`.

    source_tables : [{"name", "role"?, "note"?}, ...]   (>= 2)
    relationships : [{"parent", "child", "key",
                      "cardinality"?, "label"?, "aggregated"?}, ...]
        Modelled parent -> child: one `parent` row relates to many `child`
        rows. `aggregated=True` means `child` was pre-aggregated to one row
        per `key`, so the final table preserves the parent grain.

    Returns the sidecar path. Raises ValueError on an inconsistent spec so a
    build script fails loudly rather than shipping a misleading ERD.
    """
    output_path = Path(output_path)
    tables = _check_tables(source_tables)
    rels = _check_rels(relationships, {t["name"] for t in tables})

    doc = {
        "lineage_version": LINEAGE_VERSION,
        "final_table": final_table,
        "build_script": build_script,
        "generated": datetime.now(timezone.utc).isoformat(),
        "source_tables": tables,
        "relationships": rels,
    }
    sidecar = output_path.with_name(output_path.stem + ".lineage.json")
    sidecar.parent.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return sidecar
