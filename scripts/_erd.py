"""Render an Entity-Relationship Diagram from a lineage block.

Consumer-side counterpart to `scripts/_lineage.py`. `_lineage.write_lineage`
emits the `<stem>.lineage.json` sidecar; `profile_dataset.read_lineage` embeds
it into `logs/phase1-profile.json` as the `lineage` block; this module turns
that block into the Mermaid `erDiagram` the report puts in Data Overview.

The render is a *literal transcription* of the lineage block, never an
interpretation — the contract is `.claude/skills/report/SKILL.md`
("Entity-Relationship Diagram"). Centralising it here removes the fabrication risk of
hand-transcribing: exactly one entity per `source_tables[]`, exactly one edge
per `relationships[]`, and `final_table` never a node or an edge.

Imported the same way as `_lineage` — standalone scripts run from the repo
root with `scripts/` on `sys.path[0]`, so `from _erd import render_erd`
resolves with no package install.

Usage (CLI, for spot-checking a profile):
    python scripts/_erd.py logs/phase1-profile.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# parent-symbol + "--" + child-symbol, taken verbatim from the crow's-foot
# table in report/SKILL.md. Keep this dict and that table identical.
_CARDINALITY_EDGE = {
    "one-to-many": "||--o{",
    "many-to-one": "}o--||",
    "one-to-one": "||--||",
    "many-to-many": "}o--o{",
}


class LineageError(ValueError):
    """The lineage block cannot be rendered into a faithful ERD.

    Raised rather than emitting a degraded diagram — per the contract, a
    multi-table dataset with a broken lineage block gets a textual note in
    Data Overview, not an invented ERD.
    """


def _entity(name: str) -> str:
    """Mermaid-safe entity id: upper-snake-case, no spaces or dots.

    Applied to every `source_tables[].name` and to both sides of every edge
    so an entity and its references always collapse to the same token
    (`POS_CASH_balance` -> `POS_CASH_BALANCE`).
    """
    token = re.sub(r"[^0-9A-Za-z]+", "_", str(name)).strip("_").upper()
    if not token:
        raise LineageError(f"source table name {name!r} has no usable characters")
    return token


def render_erd(lineage: dict | None) -> str | None:
    """Render the lineage block as a Data-Overview-ready ERD snippet.

    `lineage` is the block as it appears in `logs/phase1-profile.json`:

    - ``None``                    -> single-source dataset; returns ``None``
                                     (caller omits the ERD section entirely).
    - has an ``"error"`` key      -> sidecar was unreadable; raises
                                     ``LineageError`` (caller writes the
                                     "could not be parsed" note instead).
    - ``source_tables`` +
      ``relationships``           -> returns the Markdown snippet: a fenced
                                     ```mermaid erDiagram block, then a
                                     one-line-per-table legend, then the
                                     aggregated-grain note if any edge is
                                     pre-aggregated.

    The diagram has exactly ``len(source_tables)`` entities and exactly
    ``len(relationships)`` edges. ``final_table`` is never a node or an edge.
    Raises ``LineageError`` on any internal inconsistency so the report fails
    loudly rather than shipping a misleading ERD.
    """
    if lineage is None:
        return None
    if "error" in lineage:
        raise LineageError(
            f"lineage sidecar present but unreadable: {lineage['error']}"
        )

    source_tables = lineage.get("source_tables")
    relationships = lineage.get("relationships")
    if not source_tables:
        raise LineageError("lineage block has no source_tables")
    if relationships is None:
        raise LineageError("lineage block has no relationships list")

    # name (sidecar) -> mermaid id, deduped so two raw names that normalise to
    # the same token (e.g. "pos cash" / "pos.cash") are caught, not silently
    # merged into one entity.
    ids: dict[str, str] = {}
    for t in source_tables:
        raw = str(t["name"])
        token = _entity(raw)
        clash = next((n for n, tk in ids.items() if tk == token and n != raw), None)
        if clash is not None:
            raise LineageError(
                f"source tables {clash!r} and {raw!r} both normalise to "
                f"entity {token!r}; cannot draw distinct nodes"
            )
        ids[raw] = token

    final_token = _entity(lineage["final_table"]) if lineage.get("final_table") else None

    # Pass 1: validate every relationship and accumulate, per entity, the join
    # keys it participates in. These keys are the *only* columns the lineage
    # block actually declares, so they are the only attributes we may draw —
    # listing them turns the empty boxes into the attributed-entity style
    # without inventing a schema (contract: literal transcription only). The
    # key is PK on the parent (its identifying key for the join) and FK on the
    # child. Mermaid requires a type token; `id` is accurate for a join key
    # and asserts no fabricated SQL dtype.
    attrs: dict[str, dict[str, set[str]]] = {tok: {} for tok in ids.values()}
    edges: list[str] = []
    for r in relationships:
        parent_raw, child_raw = str(r["parent"]), str(r["child"])
        for side in (parent_raw, child_raw):
            if side not in ids:
                raise LineageError(
                    f"relationship references {side!r} which is not a declared "
                    f"source table {sorted(ids)}"
                )
        parent, child = ids[parent_raw], ids[child_raw]
        if final_token is not None and final_token in (parent, child):
            raise LineageError(
                f"relationship uses final_table {lineage['final_table']!r} as a "
                "node; final_table is the flattened output, never a participant"
            )
        cardinality = r.get("cardinality", "one-to-many")
        edge = _CARDINALITY_EDGE.get(cardinality)
        if edge is None:
            raise LineageError(
                f"cardinality {cardinality!r} not in {sorted(_CARDINALITY_EDGE)}"
            )
        attr = re.sub(r"[^0-9A-Za-z_]+", "_", str(r["key"])).strip("_")
        attrs[parent].setdefault(attr, set()).add("PK")
        attrs[child].setdefault(attr, set()).add("FK")
        label = str(r["key"])
        if r.get("label"):
            label = f"{label} ({r['label']})"
        # parent on the left, child on the right (contract, verbatim).
        edges.append(f'    {parent} {edge} {child} : "{label}"')

    diagram = ["```mermaid", "erDiagram"]
    # Emit every source table explicitly (an entity with no edge would
    # otherwise vanish), each with its declared join keys as attributes — the
    # entity count stays equal to len(source_tables).
    for raw, token in ids.items():
        keys = attrs[token]
        if not keys:
            diagram.append(f"    {token} {{")
            diagram.append("    }")
            continue
        diagram.append(f"    {token} {{")
        for attr, markers in keys.items():
            diagram.append(f"        id {attr} {', '.join(sorted(markers))}")
        diagram.append("    }")
    diagram.extend(edges)
    diagram.append("```")

    # one legend line per source table, in declared order
    legend = ["", "**Source tables**", ""]
    for t in source_tables:
        token = ids[str(t["name"])]
        role = t.get("role", "table")
        bits = f"`{token}` — {role}"
        if t.get("note"):
            bits += f": {t['note']}"
        legend.append(f"- {bits}")

    note: list[str] = []
    aggregated = [r for r in relationships if r.get("aggregated")]
    if aggregated:
        keys = ", ".join(sorted({str(r["key"]) for r in aggregated}))
        note = [
            "",
            f"Relationships keyed on {keys} were rolled up to one row per key "
            "before joining, so the final table keeps the base table's grain "
            "(no row multiplication).",
        ]

    return "\n".join(diagram + legend + note) + "\n"


def main() -> int:
    # legends carry em-dashes; the spot-check CLI must not mojibake them on a
    # cp1252 Windows console (the returned string is UTF-8 either way).
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    profile_path = Path(sys.argv[1])
    try:
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print(f"cannot read profile {profile_path}: {e}", file=sys.stderr)
        return 1
    lineage = profile.get("lineage")
    try:
        erd = render_erd(lineage)
    except LineageError as e:
        print(f"no ERD: {e}", file=sys.stderr)
        return 1
    if erd is None:
        print("single-source dataset — no ERD section", file=sys.stderr)
        return 0
    print(erd)
    return 0


if __name__ == "__main__":
    sys.exit(main())
