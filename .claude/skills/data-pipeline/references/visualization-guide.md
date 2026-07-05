# Visualization Guide

Reference loaded by the `viz`. Pick the chart type that fits the insight, not the variable types.

## Chart-by-insight lookup

| Insight type | Chart | Variant when |
|---|---|---|
| Comparison across categories | Bar | Few categories, ordered values |
| Comparison across categories (many) | Horizontal bar | n > 8 categories |
| Comparison across two categorical splits | Grouped / stacked bar | Stacked when parts of a whole |
| Distribution of one numeric | Histogram or KDE | KDE when smoothness matters |
| Distribution by group | Violin or box | Violin shows shape, box shows summary |
| Two numerics, relationship | Scatter | Add regression line if r > 0.3 |
| Two numerics, dense | Hexbin or 2D KDE | n > 5,000 |
| Two categoricals | Mosaic or heatmap | Heatmap when continuous color encodes count |
| Time series, single | Line | Add rolling mean if noisy |
| Time series, multiple | Small multiples | One panel per series |
| Composition over time | Stacked area | Parts of a whole |
| Geographic | Choropleth or scatter map | Choropleth for regions, scatter for points |
| Hierarchy / part-whole | Treemap or sunburst | Treemap for size emphasis |
| Distributions across many groups | Ridge plot | n_groups 5–20 |

## Styling rules

- **Title** that states the takeaway, not the variables. "Revenue grew 38% in Q3" beats "Revenue by quarter".
- **Axis labels** with units. "Revenue (USD, thousands)" beats "Revenue".
- **Color**: Okabe-Ito palette by default (color-blind safe). See `assets/chart-theme.json`.
- **Legend** only when needed. If one series, drop it.
- **Sources line** at the bottom: "Source: <dataset>, n=<sample size>".
- **No 3D**. Ever.
- **No dual-axis** unless the relationship is the point and both axes are clearly labeled.

## Layout rules (anti-clipping, anti-overlap)

A chart that is technically correct but visually broken (clipped labels, legend on top of bars, missing % on share charts) is a defect. Fix it before saving.

- **Always** combine `plt.tight_layout()` with `savefig(..., bbox_inches="tight")`. Use both.
- **Value labels on every bar** — not only the top one. For shares, write `value (NN%)`. For absolutes, optionally append `(NN% of max)` to give scale.
- **Horizontal bars** — set `ax.set_xlim(0, max_value * 1.18)` so end-of-bar text does not collide with the frame. Mirror for vertical bars on the y-axis.
- **Stacked share bars** — render the percentage inside each segment if it is wide enough; otherwise place it outside with a small leader. Never let a segment go unlabeled when % is the point of the chart.
- **Legend placement** — outside the axes by default: `bbox_to_anchor=(1.02, 1), loc="upper left"` (right side) or `bbox_to_anchor=(0.5, -0.15), loc="upper center", ncol=N` (below). Never sit on top of data points or bars.
- **Long category labels** — prefer horizontal bars over rotated text once n_categories > 8. If you must rotate, use 30–45° with `ha="right"`.
- **Thousands separators** on numeric axes: `from matplotlib.ticker import FuncFormatter` (NOT from `matplotlib.pyplot`), then `ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:,.0f}"))`.
- **Top-most barh not clipped** — if the top bar visually touches the axes spine, increase `figsize` height or `ax.margins(y=0.02)`.
- **Close the figure** — `plt.close(fig)` after every `savefig` to release handles.

## Annotations

For insight charts, annotate:
- The specific finding (arrow + label).
- Context lines (means, medians, thresholds) where they help.
- Confidence intervals when reporting uncertainty.

## Captions

Every chart has a sibling `.caption.md` file with one declarative sentence:

> Figure shows revenue is 38% higher in segment X than Y across all four quarters of 2025.

The report agent uses this for "Figure N." labels.

## When to skip a chart

- Trivial findings (e.g., "n_unique = 1")
- Findings that are better expressed as a table
- Anything below the eda-insight-agent's score threshold

A good chart per insight beats a chart per row of data.
