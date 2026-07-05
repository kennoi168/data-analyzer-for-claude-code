# Report Structure

Reference loaded by the `report`. Defines section order, lengths, and tone.

## Section order (do not change)

1. **Cover / Title block**
2. **Executive Summary** — 3 to 5 bullets, ≤ 200 words total
3. **Data Overview** — what the data is, where it came from, how big; ERD if multi-table; full schema of the final table
4. **Data Quality** — scorecard, what was wrong, what was fixed
5. **Exploratory Analysis** — the numerical findings, with charts
6. **Key Insights** — the *interpreted* findings, ranked
7. **Recommendations** — actionable next steps
8. **Appendix** — methodology, cleaning log, reproducibility info

## Length budgets

| Section | Words | Charts |
|---|---|---|
| Executive Summary | ≤ 200 | 0 |
| Data Overview | 200–400 | 1–3 |
| Data Quality | 200–400 | 1–2 |
| Exploratory Analysis | 400–800 | 3–6 |
| Key Insights | 600–1,200 | 1 per ranked insight |
| Recommendations | 200–400 | 0 |
| Appendix | 200–600 | 0 |

If a section runs short, do not pad. State that the section is brief and why ("only one quality issue found").

## Data Overview specifics

- **ERD (conditional):** if the final table was assembled from more than one source table, include an Entity-Relationship Diagram in Data Overview, before the schema table. The Mermaid `erDiagram` (one entity per source table, join key on each edge, crow's-foot cardinality) is produced **verbatim** by `scripts/_erd.py` from the Phase 1 (Discovery & Profiling) lineage block — never hand-written. When the raw source tables are available it may optionally be supplemented (not replaced) by a validated raw-schema PNG. Single-source datasets omit the ERD section entirely. The exit-code contract and the high-fidelity-PNG rules live in `report/SKILL.md` → "Entity-Relationship Diagram"; this reference does not restate them.
- **Full schema (always):** the schema table lists every column of the final table — name, dtype, null %, role. Never truncated. For very wide tables, drop the description column before dropping any rows.

## Tone

- Declarative. "Revenue rose 38%." Not "It appears that revenue may have risen."
- Specific numbers, not vague ranges. "n=1,240, p<0.01" beats "statistically significant".
- Pair every p-value with an effect size (r, Cramér's V, η², Cohen's d). At large n, p<0.01 is cheap — the effect size is the story. The `eda-insight-agent` already attaches one to every test; carry it through, don't drop it.
- Acknowledge uncertainty where it exists. Confidence intervals over point estimates.
- No motivational filler. No "we discovered amazing things."

## Figure references

Every chart in the report:
- Numbered sequentially (Figure 1, Figure 2, ...)
- Has a one-line caption
- Is referenced in prose at least once ("see Figure 3")

## Recommendations format

Each recommendation has:
- The action (verb-led: "Investigate", "Pilot", "Discontinue")
- The evidence (which insight ID supports it)
- The expected impact (qualitative or quantitative)
- A timeline if possible

```
1. Pilot a weekend-targeted onboarding flow.
   Evidence: I-003 (weekend signups convert 2.4× weekday).
   Impact: estimated +12% conversion if applied to current weekend traffic.
   Timeline: 2-week experiment, 50/50 split.
```

## Appendix contents

Required:
- Cleaning log (full action list from `logs/phase3-cleaning.json`)
- Methodology notes — what statistical tests ran, on which columns, and the sample sizes
- Reproducibility — config used, package versions, run hash

Optional:
- Glossary if domain terms are used
- Data dictionary if not present elsewhere
