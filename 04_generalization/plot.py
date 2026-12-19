"""Plot the locked policies in each cohort and evaluation period."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd


def plot(result, output):
    data = pd.read_csv(result)
    styles = {"Seasonal naive": ("#656C75", "s"), "Weekday mean": ("#00776B", "o"),
              "ARIMA": ("#315D99", "D")}
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    fig, axes = plt.subplots(2, 2, figsize=(10, 7.3), sharex="row", sharey="row")
    legend = {}
    for row, cohort in enumerate(["Active", "Slower-moving"]):
        for col, period in enumerate(["March–April", "June–July"]):
            ax = axes[row, col]
            subset = data[data["cohort"].eq(cohort) & data["evaluation_period"].eq(period)]
            for model, (color, marker) in styles.items():
                sample = subset[subset["model"].eq(model)].drop_duplicates("buffer_pct")
                points = ax.scatter(sample["holdout_avg_closing_units_per_sku"],
                                    sample["holdout_fill_rate_pct"], c=color, marker=marker,
                                    s=56, edgecolors="white", linewidth=0.6, zorder=3)
                legend[model] = points
            ax.set_title(f"{cohort} · {period}", loc="left", weight="bold", pad=8)
            ax.grid(axis="y", alpha=0.25)
            ax.yaxis.set_major_locator(MaxNLocator(nbins=5))
            ax.tick_params(axis="both", length=0, labelsize=9)
            ax.spines[["left", "right", "top"]].set_visible(False)
            ax.spines["bottom"].set_color("#AAAFB8")
            ax.margins(x=0.09, y=0.18)
        axes[row, 0].set_ylabel("Unit fill rate (%)")
    fig.suptitle("Replenishment performance across two evaluation periods", x=0.09, y=0.96,
                 ha="left", weight="bold", fontsize=18)
    fig.text(0.091, 0.91, "Seven-day lead time · Buffers calibrated in January–February",
             color="#4A5461")
    fig.supxlabel("Average closing stock (units per SKU)", y=0.111)
    fig.legend(legend.values(), legend.keys(), loc="lower center", bbox_to_anchor=(0.5, 0.031),
               ncol=3, frameon=False)
    fig.subplots_adjust(left=0.09, right=0.975, bottom=0.18, top=0.83, hspace=0.47, wspace=0.17)
    fig.savefig(output, dpi=170, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy_results", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.policy_results, args.output)
