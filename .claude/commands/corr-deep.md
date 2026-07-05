---
description: Deep correlation analysis — Pearson, Spearman, Kendall, Cramér's V, point-biserial, mutual information.
---

Extend the standard EDA bivariate pass with:
- Pearson, Spearman, Kendall for numeric × numeric
- Cramér's V for categorical × categorical
- Point-biserial for numeric × binary
- Mutual information for all pairs

Render a full correlation heatmap with significance markers (asterisks for p<0.05, p<0.01, p<0.001) to `charts/relationships/corr-deep.png`.

Persist results to `logs/corr-deep-<ISO>.json`.
