"""Phase 6 (Visualization) for the telco_churn dataset.

One chart per ranked insight (I-001..I-009) + overview / relationships /
distribution / quality charts. Okabe-Ito palette, dpi 150, layout-rule compliant.
Writes PNGs + .caption.md under charts/telco_churn/<category>/ and prints a manifest.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "output" / "example" / "telco_churn" / "telco_churn-cleaned-2026-07-05T10-16-25Z.parquet"
RAW = ROOT / "data" / "input" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
CH = ROOT / "charts" / "example" / "telco_churn"
DPI = 150

OI = {"black": "#000000", "orange": "#E69F00", "sky": "#56B4E9", "green": "#009E73",
      "yellow": "#F0E442", "blue": "#0072B2", "vermillion": "#D55E00", "purple": "#CC79A7"}
STAY, CHURN = OI["blue"], OI["vermillion"]

plt.rcParams.update({"figure.dpi": DPI, "savefig.dpi": DPI, "font.size": 10,
                     "axes.grid": True, "grid.alpha": 0.25, "axes.axisbelow": True})

df = pd.read_parquet(CLEAN)
df["_churn"] = (df["Churn"] == "Yes").astype(int)
BASE = df["_churn"].mean()
manifest = []

def cap(catdir, cid, text):
    (catdir / f"{cid}.caption.md").write_text(text.strip() + "\n", encoding="utf-8")

def save(fig, catdir, cid, ctype, insight, caption):
    catdir.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(catdir / f"{cid}.png", bbox_inches="tight")
    plt.close(fig)
    cap(catdir, cid, caption)
    manifest.append({"id": cid, "path": (catdir / f"{cid}.png").relative_to(ROOT).as_posix(),
                     "caption_path": (catdir / f"{cid}.caption.md").relative_to(ROOT).as_posix(),
                     "type": ctype, "linked_insight": insight})

def churn_rate_bar(col, cid, title, order=None, insight=None, rotate=0):
    g = df.groupby(col)["_churn"].agg(["mean", "size"])
    if order:
        g = g.reindex(order)
    cats, rates, ns = g.index.tolist(), (g["mean"] * 100).values, g["size"].values
    fig, ax = plt.subplots(figsize=(7, 4.4))
    ax.bar(range(len(cats)), rates, color=CHURN, width=0.62)
    ax.axhline(BASE * 100, color=OI["black"], ls="--", lw=1, label=f"base {BASE*100:.1f}%")
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels([str(c) for c in cats], rotation=rotate, ha="right" if rotate else "center")
    ax.set_ylim(0, max(rates) * 1.20)
    ax.set_ylabel("churn rate %")
    ax.set_title(title)
    for i, (r, n) in enumerate(zip(rates, ns)):
        ax.text(i, r + max(rates) * 0.02, f"{r:.1f}%\n(n={n:,})", ha="center", va="bottom", fontsize=8.5)
    ax.legend(loc="upper right", frameon=True)
    return fig

def box_by_churn(col, cid, title, ylabel, d, insight):
    fig, ax = plt.subplots(figsize=(6, 4.2))
    data = [df.loc[df["_churn"] == 0, col].values, df.loc[df["_churn"] == 1, col].values]
    bp = ax.boxplot(data, patch_artist=True, widths=0.55, tick_labels=["stayed", "churned"],
                    medianprops=dict(color="black", lw=1.5), showmeans=True,
                    meanprops=dict(marker="D", markerfacecolor=OI["yellow"], markeredgecolor="black", markersize=7))
    for patch, c in zip(bp["boxes"], [STAY, CHURN]):
        patch.set_facecolor(c); patch.set_alpha(0.65)
    m0, m1 = np.mean(data[0]), np.mean(data[1])
    ax.set_ylabel(ylabel); ax.set_title(title)
    ax.text(1, m0, f" mean {m0:,.1f}", va="center", fontsize=8)
    ax.text(2, m1, f" mean {m1:,.1f}", va="center", fontsize=8)
    ax.annotate(f"Cohen's d = {d}", xy=(0.98, 0.02), xycoords="axes fraction",
                ha="right", va="bottom", fontsize=9, style="italic",
                bbox=dict(boxstyle="round", fc="white", ec="0.7"))
    return fig

INS = CH / "insights"

# I-001 Contract
save(churn_rate_bar("Contract", "I-001", "Churn rate by contract type",
                    order=["Month-to-month", "One year", "Two year"], insight="I-001"),
     INS, "I-001", "bar", "I-001",
     "Month-to-month customers churn at 42.7% (1.61x base) versus 2.8% on two-year contracts (Cramer's V=0.41) - contract length is the strongest single lever.")

# I-003 OnlineSecurity
save(churn_rate_bar("OnlineSecurity", "I-003", "Churn rate by Online Security add-on",
                    order=["No", "Yes", "No internet service"], insight="I-003"),
     INS, "I-003", "bar", "I-003",
     "Customers without Online Security churn at 41.8% (1.57x base) versus ~15% for subscribers (Cramer's V=0.35).")

# I-004 TechSupport
save(churn_rate_bar("TechSupport", "I-004", "Churn rate by Tech Support add-on",
                    order=["No", "Yes", "No internet service"], insight="I-004"),
     INS, "I-004", "bar", "I-004",
     "Customers without Tech Support churn at 41.6% (1.57x base), nearly identical leverage to Online Security (Cramer's V=0.34).")

# I-006 PaymentMethod
save(churn_rate_bar("PaymentMethod", "I-006", "Churn rate by payment method",
                    order=["Electronic check", "Mailed check", "Bank transfer (automatic)", "Credit card (automatic)"],
                    insight="I-006", rotate=25),
     INS, "I-006", "bar", "I-006",
     "Electronic-check payers churn at 45.3% (1.71x base) - the highest rate of any single level; auto-pay methods sit below the base rate.")

# I-005 InternetService
save(churn_rate_bar("InternetService", "I-005", "Churn rate by internet service",
                    order=["Fiber optic", "DSL", "No"], insight="I-005"),
     INS, "I-005", "bar", "I-005",
     "Fiber-optic customers churn at 41.9% (1.58x base) versus 7.4% with no internet - the premium tier churns ~5.7x the basic tier.")

# I-002 tenure
save(box_by_churn("tenure", "I-002", "Tenure (months) by churn status", "tenure (months)", -0.85, "I-002"),
     INS, "I-002", "box", "I-002",
     "Churners average 18.0 months of tenure versus 37.6 for stayers (Cohen's d=-0.85, large) - the first year is the critical retention window.")

# I-008 add-ons grouped (No vs Yes churn rate across 4 add-ons)
addons = ["OnlineSecurity", "TechSupport", "OnlineBackup", "DeviceProtection"]
levels = ["No", "Yes", "No internet service"]
lvl_colors = {"No": OI["vermillion"], "Yes": OI["blue"], "No internet service": OI["sky"]}
fig, ax = plt.subplots(figsize=(9, 4.8))
x = np.arange(len(addons)); w = 0.26
for k, lvl in enumerate(levels):
    rates = [df.loc[df[a] == lvl, "_churn"].mean() * 100 for a in addons]
    bars = ax.bar(x + (k - 1) * w, rates, w, label=lvl, color=lvl_colors[lvl])
    for xi, r in zip(x + (k - 1) * w, rates):
        ax.text(xi, r + 1, f"{r:.0f}", ha="center", va="bottom", fontsize=8)
ax.axhline(BASE * 100, color=OI["black"], ls="--", lw=1, label=f"base {BASE*100:.1f}%")
ax.set_xticks(x); ax.set_xticklabels(addons, rotation=15, ha="right")
ax.set_ylim(0, 50); ax.set_ylabel("churn rate %")
ax.set_title("Churn rate across optional add-ons, by subscription level")
ax.legend(bbox_to_anchor=(1.02, 1), loc="upper left", frameon=True)
save(fig, INS, "I-008", "grouped_bar", "I-008",
     "Across all four optional add-ons the 'No' level lifts churn to ~39-42% (1.47-1.57x base) while subscribers stay well below base - low attach rate is a systemic churn signal.")

# I-007 MonthlyCharges
save(box_by_churn("MonthlyCharges", "I-007", "Monthly charges by churn status", "MonthlyCharges ($)", 0.45, "I-007"),
     INS, "I-007", "box", "I-007",
     "Churners pay higher monthly charges (mean $74.4 vs $61.3, Cohen's d=+0.45) - higher recurring bills push customers out.")

# I-009 SeniorCitizen
sc = df.copy(); sc["Senior"] = sc["SeniorCitizen"].map({0: "Non-senior", 1: "Senior"})
g = sc.groupby("Senior")["_churn"].agg(["mean", "size"]).reindex(["Senior", "Non-senior"])
fig, ax = plt.subplots(figsize=(5.8, 4))
rates, ns = (g["mean"] * 100).values, g["size"].values
ax.bar(range(2), rates, color=[CHURN, STAY], width=0.55)
ax.axhline(BASE * 100, color=OI["black"], ls="--", lw=1, label=f"base {BASE*100:.1f}%")
ax.set_xticks(range(2)); ax.set_xticklabels(g.index.tolist())
ax.set_ylim(0, max(rates) * 1.20); ax.set_ylabel("churn rate %")
ax.set_title("Churn rate by senior-citizen status")
for i, (r, n) in enumerate(zip(rates, ns)):
    ax.text(i, r + max(rates) * 0.02, f"{r:.1f}%\n(n={n:,})", ha="center", va="bottom", fontsize=9)
ax.legend(loc="upper right")
save(fig, INS, "I-009", "bar", "I-009",
     "Senior citizens churn at 41.7% (1.57x base) but are a small 16% segment (Cramer's V=0.15) - real but limited actionability.")

# ---- overview ----
OV = CH / "overview"
vc = df["Churn"].value_counts().reindex(["No", "Yes"])
fig, ax = plt.subplots(figsize=(5.5, 4))
ax.bar(["No (stayed)", "Yes (churned)"], vc.values, color=[STAY, CHURN], width=0.6)
ax.set_ylim(0, vc.max() * 1.18); ax.set_ylabel("customers")
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
ax.set_title("Target distribution (Churn) - n=7,043")
for i, v in enumerate(vc.values):
    ax.text(i, v + vc.max() * 0.02, f"{v:,}\n({v/len(df)*100:.1f}%)", ha="center", va="bottom", fontsize=9)
save(fig, OV, "target_distribution", "bar", None,
     "Mild class imbalance: 26.5% of the 7,043 customers churned.")

# feature predictive strength
strength = [("Contract", 0.410, "V"), ("OnlineSecurity", 0.347, "V"), ("TechSupport", 0.343, "V"),
            ("tenure", 0.352, "|r_pb|"), ("InternetService", 0.322, "V"), ("PaymentMethod", 0.303, "V"),
            ("OnlineBackup", 0.292, "V"), ("DeviceProtection", 0.281, "V"), ("TotalCharges", 0.198, "|r_pb|"),
            ("MonthlyCharges", 0.193, "|r_pb|"), ("SeniorCitizen", 0.150, "V"),
            ("PhoneService", 0.012, "V"), ("gender", 0.008, "V")]
strength.sort(key=lambda s: s[1])
fig, ax = plt.subplots(figsize=(7.5, 5.5))
names, vals = [s[0] for s in strength], [s[1] for s in strength]
colors = [OI["green"] if v >= 0.30 else (OI["sky"] if v >= 0.10 else "0.7") for v in vals]
ax.barh(range(len(names)), vals, color=colors)
ax.set_yticks(range(len(names))); ax.set_yticklabels(names)
ax.set_xlim(0, max(vals) * 1.18)
ax.axvline(0.10, color=OI["black"], ls=":", lw=1, label="effect-size floor 0.10")
ax.set_xlabel("association strength vs Churn (Cramer's V or |point-biserial r|)")
ax.set_title("Feature predictive strength vs churn")
for i, (v, kind) in enumerate(zip(vals, [s[2] for s in strength])):
    ax.text(v + max(vals) * 0.01, i, f"{v:.2f} {kind}", va="center", fontsize=8.5)
ax.legend(loc="lower right"); ax.margins(y=0.02)
save(fig, OV, "feature_strength", "barh", None,
     "Contract length tops the ranking, followed by service add-ons and tenure; gender and PhoneService fall below the 0.10 effect-size floor (non-drivers).")

# ---- relationships ----
REL = CH / "relationships"
cols = ["tenure", "MonthlyCharges", "TotalCharges", "_churn"]
corr = df[cols].corr()
labels = ["tenure", "MonthlyCharges", "TotalCharges", "Churn"]
fig, ax = plt.subplots(figsize=(5.8, 5))
im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
ax.set_xticks(range(len(labels))); ax.set_xticklabels(labels, rotation=40, ha="right")
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels)
for i in range(len(labels)):
    for j in range(len(labels)):
        v = corr.values[i, j]
        ax.text(j, i, f"{v:.2f}", ha="center", va="center",
                color="white" if abs(v) > 0.55 else "black", fontsize=9)
fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Pearson r")
ax.set_title("Correlation - numeric features + churn")
save(fig, REL, "correlation_heatmap", "heatmap", None,
     "TotalCharges is collinear with tenure (r=0.83, the VIF=9.5 multicollinearity flag); tenure correlates negatively with churn (-0.35).")

# segment heatmap: Contract x InternetService churn rate
piv = df.pivot_table(index="Contract", columns="InternetService", values="_churn", aggfunc="mean") * 100
piv = piv.reindex(index=["Month-to-month", "One year", "Two year"], columns=["Fiber optic", "DSL", "No"])
fig, ax = plt.subplots(figsize=(6.8, 4))
im = ax.imshow(piv.values, cmap="OrRd", vmin=0, vmax=60, aspect="auto")
ax.set_xticks(range(piv.shape[1])); ax.set_xticklabels(piv.columns)
ax.set_yticks(range(piv.shape[0])); ax.set_yticklabels(piv.index)
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        v = piv.values[i, j]
        ax.text(j, i, "n/a" if np.isnan(v) else f"{v:.0f}%", ha="center", va="center",
                color="white" if (not np.isnan(v) and v > 33) else "black", fontsize=10)
fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="churn rate %")
ax.set_xlabel("internet service"); ax.set_ylabel("contract")
ax.set_title("Churn rate by contract x internet service")
save(fig, REL, "segment_contract_internet", "heatmap", None,
     "The highest-risk cell is month-to-month fiber-optic customers; two-year contracts stay low-churn regardless of internet tier.")

# ---- distribution ----
DIST = CH / "distribution"
nums = ["tenure", "MonthlyCharges", "TotalCharges"]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
for ax, c in zip(axes, nums):
    ax.hist([df.loc[df["_churn"] == 0, c], df.loc[df["_churn"] == 1, c]], bins=25,
            stacked=False, color=[STAY, CHURN], label=["stayed", "churned"], alpha=0.8)
    ax.set_title(c); ax.set_xlabel(c); ax.set_ylabel("count")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.legend(fontsize=8)
fig.suptitle("Numeric feature distributions by churn status (cleaned)", y=1.02, fontsize=12)
save(fig, DIST, "numeric_distributions", "histogram", None,
     "Churn concentrates at low tenure and high monthly charges; the tenure spike at 0-2 months is the new-customer churn cliff.")

# ---- quality ----
Q = CH / "quality"
raw = pd.read_csv(RAW)
blank = raw["TotalCharges"].astype(str).str.strip().eq("")
n_blank = int(blank.sum())
fig, ax = plt.subplots(figsize=(6.5, 4))
ax.bar(["valid numeric", "blank ' ' (pre-clean)"], [len(raw) - n_blank, n_blank],
       color=[OI["green"], OI["vermillion"]], width=0.55)
ax.set_ylabel("rows"); ax.set_title("TotalCharges data quality (pre-clean)")
ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
ax.set_ylim(0, len(raw) * 1.12)
for i, v in enumerate([len(raw) - n_blank, n_blank]):
    ax.text(i, v + len(raw) * 0.015, f"{v:,}", ha="center", va="bottom", fontsize=9)
ax.annotate("all 11 blanks were tenure==0\nnew customers -> imputed to 0",
            xy=(1, n_blank), xytext=(0.55, len(raw) * 0.55), fontsize=8.5,
            arrowprops=dict(arrowstyle="->", color="0.4"),
            bbox=dict(boxstyle="round", fc="white", ec="0.7"))
save(fig, Q, "totalcharges_quality", "bar", None,
     "The only quality defect: 11 of 7,043 TotalCharges cells were whitespace blanks, all tenure==0 new customers, imputed to 0 in Phase 3 (98.2 -> 100.0).")

print(json.dumps({"n_charts": len(manifest), "charts": manifest}, indent=2))
