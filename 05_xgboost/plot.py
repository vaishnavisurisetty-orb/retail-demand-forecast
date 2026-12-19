"""Plot held-out 14-day WAPE and the fill-rate trade-offs of evaluated policies."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

COLORS = {
    "Seasonal naive": "#747C85", "Weekday mean": "#167568", "ARIMA": "#365D93",
    "XGBoost": "#A85139", "XGBoost + Optuna": "#7A3D91",
}
FACETS = [("March–April", "Active"), ("June–July", "Active"), ("Oct–Nov", "Original active"),
          ("March–April", "Slower-moving"), ("June–July", "Slower-moving")]


def plot(metrics, policies, output):
    results = pd.read_csv(metrics)
    decisions = pd.read_csv(policies)
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.3))
    labels = ["Seasonal naive", "Weekday mean", "ARIMA", "XGBoost", "XGB + Optuna"]
    for ax, (period, cohort) in zip(axes.flat, FACETS):
        data = results[results.period.eq(period) & results.cohort.eq(cohort) & results.horizon.eq(14)]
        values = data.set_index("model").reindex(COLORS)["wape_pct"]
        bars = ax.barh(list(range(len(labels))), values, color=list(COLORS.values()), height=.65)
        ax.bar_label(bars, labels=[f"{value:.1f}%" for value in values], padding=4, fontsize=8)
        ax.set_yticks(range(len(labels)), labels=labels, fontsize=8)
        ax.invert_yaxis()
        ax.set_title(f"{period} · {cohort}", loc="left", weight="bold", fontsize=10)
        ax.grid(axis="x", alpha=.2)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, labelsize=8)
        ax.set_xlim(0, values.max() * 1.3)
        ax.spines[["left", "right", "top"]].set_visible(False)
    axes[1, 2].axis("off")
    fig.suptitle("14-day forecast error by period and SKU cohort", x=.117, ha="left", weight="bold", fontsize=17)
    fig.text(.117, .91, "WAPE on comparable archived windows · Lower is better", color="#475666")
    fig.subplots_adjust(left=.118, right=.98, bottom=.09, top=.83, wspace=.56, hspace=.55)
    fig.savefig(output / "Forecast_WAPE_by_Cohort.png", dpi=165, facecolor="white")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.6, 4.8), layout="constrained")
    rows = decisions[decisions["period"].eq("Oct–Nov")].drop_duplicates(["model", "buffer_pct"])
    for model, color in COLORS.items():
        data = rows[rows.model.eq(model)]
        ax.scatter(data.avg_closing_units_per_sku, data.fill_rate_pct,
                   label=model, s=65, color=color, edgecolors="white")
    ax.set_title("October–November replenishment", loc="left", fontsize=15, weight="bold")
    ax.set_xlabel("Average closing stock (units per SKU)")
    ax.set_ylabel("Simulated unit fill rate (%)")
    ax.grid(alpha=.2)
    ax.set_axisbelow(True)
    ax.spines[["right", "top"]].set_visible(False)
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(output / "October_November_Stock_and_Fill.png", dpi=165, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    plot(args.results / "forecast_metrics.csv", args.results / "policy_results.csv", args.results)
