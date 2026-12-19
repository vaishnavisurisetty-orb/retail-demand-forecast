"""Plot achieved holdout inventory and service for the validation-selected policies."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd


def plot(results, output):
    data = pd.read_csv(results)
    methods = {
        "Seasonal naive": ("#6B7178", "s"),
        "Weekday mean": ("#00796B", "o"),
        "ARIMA": ("#315D99", "D"),
    }
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    fig.patch.set_facecolor("#FFFFFF")
    for ax, lead in zip(axes, [3, 7]):
        for model, (color, marker) in methods.items():
            rows = data[data["lead_time_days"].eq(lead) & data["model"].eq(model)]
            ax.scatter(rows["holdout_avg_closing_units_per_sku"], rows["holdout_fill_rate_pct"],
                       label=model, color=color, marker=marker, s=90, linewidth=0.8,
                       edgecolors="white", zorder=3)
        ax.set_title(f"{lead}-day supplier lead time", weight="bold", loc="left", pad=12)
        ax.grid(axis="y", alpha=0.24)
        ax.set_xlim(700, 2700)
        ax.set_ylim(77, 94)
        ax.set_xticks([1000, 1500, 2000, 2500])
        ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color("#9DA4AD")
        ax.tick_params(length=0, pad=8)
    axes[0].set_ylabel("Unit fill rate (%)", labelpad=11)
    fig.supxlabel("Average closing stock (units per SKU)", y=0.146)
    fig.suptitle("Holdout stock and fill rate", fontsize=21, weight="bold", x=0.086, ha="left", y=0.965)
    fig.text(0.087, 0.893, "Each point is a buffer selected on validation for one of three inventory targets.",
             color="#4A5461")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.04),
               ncol=3, frameon=False)
    fig.subplots_adjust(left=0.088, right=0.976, bottom=0.24, top=0.79, wspace=0.20)
    fig.savefig(output, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policies", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    plot(args.policies, args.output)
