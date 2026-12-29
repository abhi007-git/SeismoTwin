from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path("experiments/statistical_robustness")
SENS = Path("experiments/containment_sensitivity")
FIG = ROOT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

summary = pd.read_csv(SENS / "containment_sensitivity_overall_summary.csv")
degree = pd.read_csv(ROOT / "degree_vs_other_strategies.csv")
baseline = pd.read_csv(ROOT / "policy_vs_baseline.csv")

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "font.size": 9,
    "axes.titlesize": 12,
    "axes.labelsize": 10,
    "legend.fontsize": 8,
    "figure.facecolor": "white",
    "axes.facecolor": "white"
})

# Figure 1: Highest-degree performance as containment success changes.
fig, ax = plt.subplots(figsize=(7.5, 4.8))

for budget in [0.01, 0.05, 0.10]:
    data = summary[
        (summary.strategy == "highest_spatial_degree") &
        (summary.allocation == "global") &
        (summary.budget_fraction == budget)
    ].sort_values("containment_success_probability")

    ax.plot(
        data.containment_success_probability * 100,
        data.mean_affected_buildings,
        marker="o",
        linewidth=2,
        label=f"{budget:.0%} inspection budget"
    )

ax.set(
    xlabel="Containment success probability (%)",
    ylabel="Mean affected buildings",
    title="Impact of containment reliability on intervention outcomes"
)
ax.grid(alpha=0.25)
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "figure_01_containment_effectiveness.png")
plt.close(fig)

# Figure 2: Strategy comparison at 70% containment and 5% budget.
data = summary[
    (summary.containment_success_probability == 0.7) &
    (summary.budget_fraction == 0.05)
].copy()

strategies = sorted(data.strategy.unique())
allocations = ["global", "region_stratified"]
x = np.arange(len(strategies))
width = 0.36

fig, ax = plt.subplots(figsize=(10, 5.5))

for i, allocation in enumerate(allocations):
    vals = [
        data[
            (data.strategy == strategy) &
            (data.allocation == allocation)
        ].mean_affected_buildings.iloc[0]
        for strategy in strategies
    ]
    ax.bar(
        x + (i - 0.5) * width,
        vals,
        width,
        label=allocation.replace("_", " ").title()
    )

ax.set_xticks(x)
ax.set_xticklabels(
    [s.replace("_", "\n") for s in strategies],
    rotation=0,
    ha="center"
)
ax.set_ylabel("Mean affected buildings")
ax.set_title("Inspection strategy comparison (70% containment, 5% budget)")
ax.grid(axis="y", alpha=0.25)
ax.legend()
fig.tight_layout()
fig.savefig(FIG / "figure_02_strategy_comparison.png")
plt.close(fig)

# Figure 3: Paired degree advantage against competing strategies.
data = degree[
    (degree.containment_probability == 0.7) &
    (degree.allocation == "global") &
    (degree.budget_fraction == 0.05)
].sort_values("mean_degree_advantage")

fig, ax = plt.subplots(figsize=(8, 5))

labels = [
    s.replace("_", " ") for s in data.compared_strategy
]
y = np.arange(len(data))

ax.errorbar(
    data.mean_degree_advantage,
    y,
    xerr=[
        data.mean_degree_advantage - data.advantage_ci95_low,
        data.advantage_ci95_high - data.mean_degree_advantage
    ],
    fmt="o",
    capsize=4
)
ax.axvline(0, linestyle="--", linewidth=1)
ax.set_yticks(y)
ax.set_yticklabels(labels)
ax.set_xlabel("Additional affected buildings under competitor")
ax.set_title(
    "Paired advantage of highest spatial degree\n"
    "(70% containment, global allocation, 5% budget)"
)
ax.grid(axis="x", alpha=0.25)
fig.tight_layout()
fig.savefig(FIG / "figure_03_paired_degree_advantage.png")
plt.close(fig)

# Figure 4: Heatmap of degree wins across containment and budgets.
data = degree[degree.allocation == "global"].copy()
data["degree_win"] = data.degree_win_fraction * 100

pivot = data.pivot_table(
    index="compared_strategy",
    columns=["containment_probability", "budget_fraction"],
    values="degree_win"
)

fig, ax = plt.subplots(figsize=(11, 5.5))
im = ax.imshow(pivot.values, aspect="auto", vmin=0, vmax=100)

ax.set_yticks(np.arange(len(pivot.index)))
ax.set_yticklabels([s.replace("_", " ") for s in pivot.index])

column_labels = [
    f"{c:.0%}\n{b:.0%}"
    for c, b in pivot.columns
]
ax.set_xticks(np.arange(len(column_labels)))
ax.set_xticklabels(column_labels)
ax.set_xlabel("Containment probability / inspection budget")
ax.set_title("Frequency of paired wins by highest spatial degree (%)")

for i in range(pivot.shape[0]):
    for j in range(pivot.shape[1]):
        value = pivot.iloc[i, j]
        ax.text(j, i, f"{value:.0f}", ha="center", va="center", fontsize=8)

fig.colorbar(im, ax=ax, label="Paired win frequency (%)")
fig.tight_layout()
fig.savefig(FIG / "figure_04_degree_win_heatmap.png")
plt.close(fig)

# Export a compact table of the strongest and weakest comparisons.
selected = baseline.sort_values(
    "mean_reduction", ascending=False
).head(15)

selected.to_csv(
    ROOT / "top_15_policy_improvements.csv",
    index=False
)

print("FIGURES CREATED:")
for path in sorted(FIG.glob("*.png")):
    print(path, f"({path.stat().st_size:,} bytes)")

print("\nTOP POLICY IMPROVEMENTS:")
print(selected[[
    "containment_probability",
    "strategy",
    "allocation",
    "budget_fraction",
    "mean_reduction",
    "reduction_ci95_low",
    "reduction_ci95_high",
    "holm_adjusted_p"
]].to_string(index=False))

print("\nAll figures use the original experiment CSVs.")
