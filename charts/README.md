# charts/

Generated visualizations from the `viz`.

```
charts/
├── overview/        shape, dtypes, missing-value heatmap
├── quality/         outliers, duplicates, integrity violations
├── distribution/    univariate plots
├── relationships/   bivariate, correlation heatmap
└── insights/        one chart per ranked insight (I-001.png, ...)
```

Each chart has a sibling `<id>.caption.md` with a one-line takeaway used by the report agent.

Default format: PNG. Plotly outputs are HTML when `/viz --interactive` is used.
