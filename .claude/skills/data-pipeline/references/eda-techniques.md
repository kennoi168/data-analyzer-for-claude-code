# EDA Techniques

Reference loaded by the `eda-insight-agent` (Phase 4). Load on demand.

## Correlation method choice

| Pair type | Method | When to use |
|---|---|---|
| Numeric × numeric (both ~normal) | Pearson | Linear relationship, normal-ish |
| Numeric × numeric (skewed/non-linear monotonic) | Spearman | Rank-based, robust to outliers |
| Numeric × numeric (small n, ordinal) | Kendall | Small samples, ordinal data |
| Categorical × categorical | Chi-squared + Cramér's V | Independence + effect size |
| Numeric × binary | Point-biserial | Special case of Pearson |
| Numeric × categorical (k-way) | ANOVA / Kruskal-Wallis | Parametric / non-parametric |
| Any × any | Mutual information | Captures non-monotonic relations |

Always report both the test statistic and the p-value, plus the sample size.

## Distribution tests

| Test | Use for |
|---|---|
| Shapiro-Wilk | Normality, n < 5000 |
| Anderson-Darling | Normality, larger n |
| Kolmogorov-Smirnov | Compare two distributions |
| Levene | Equality of variances |

A normal-looking histogram is not enough — confirm with a test before applying parametric methods.

## Multivariate

- **VIF (Variance Inflation Factor)**: detects multicollinearity. VIF > 5 = warning, > 10 = serious.
- **PCA**: if first 2 components explain > 80% of variance, the data has strong latent structure.
- **Hopkins statistic**: measures cluster tendency. > 0.75 suggests data has clusters.

## Time-series

| Test / Method | Purpose |
|---|---|
| ADF (Augmented Dickey-Fuller) | Stationarity |
| KPSS | Stationarity (complementary to ADF) |
| Mann-Kendall | Monotonic trend |
| ACF / PACF | Autocorrelation, identify ARIMA orders |
| STL decomposition | Trend, seasonal, residual breakdown |
| PELT / Bai-Perron | Structural breaks |

If `/set-date` is set, run at least: stationarity (ADF), trend (Mann-Kendall), seasonal decomposition (STL).

## Effect sizes

p-values without effect sizes are misleading at large n. Always pair:

| For | Effect size |
|---|---|
| Two means | Cohen's d |
| ANOVA | eta-squared / omega-squared |
| Correlation | r itself |
| Categorical | Cramér's V, phi |
| Regression | R² / adjusted R² |

Reporting threshold for the `eda-insight-agent` (Phase 5 step): only surface findings where effect size is at least "small" (Cohen's d > 0.2, r > 0.1, Cramér's V > 0.1).

## Sampling for performance

For pairwise tests on > 30 columns or rows > 1M:
- Sample to top 30 numeric columns by variance + top 10 categorical by usefulness signal.
- For row sampling, use stratified sampling on the target column if set, else uniform random.
- Always report the sample size used.
