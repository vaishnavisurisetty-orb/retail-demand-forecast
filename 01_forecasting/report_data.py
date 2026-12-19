import argparse
import json
from pathlib import Path

import pandas as pd


def export_snapshot(prepared, results, destination):
    metrics = pd.read_csv(results / "forecast_metrics.csv")
    simulation = pd.read_csv(results / "policy_simulation.csv")
    sku_metrics = pd.read_csv(results / "sku_metrics.csv", dtype={"sku": str})
    data_audit = pd.read_csv(prepared / "data_audit.csv")
    cohort = pd.read_csv(results / "cohort.csv", dtype={"sku": str})
    holdout = metrics.query("split == 'holdout' and horizon == 14").sort_values("wape_pct")
    winner = holdout.loc[holdout["selected_on_validation"], "model"].iat[0]
    exceptions = (sku_metrics[sku_metrics["split"].eq("holdout")
                              & sku_metrics["horizon"].eq(14)
                              & sku_metrics["model"].eq(winner)]
                  .sort_values("absolute_error", ascending=False).copy())
    exceptions["review_action"] = "Review weekly order assumptions"
    exceptions.loc[exceptions["bias_pct"].lt(-10), "review_action"] = "Review systematic underforecast"
    exceptions.loc[exceptions["bias_pct"].gt(10), "review_action"] = "Review systematic overforecast"

    sheets = {
        "Forecast review": holdout[["model", "wape_pct", "bias_pct", "fallback_windows"]],
        "Replenishment": simulation.drop(columns=["demand_proxy_units", "served_units"]),
        "SKU review": exceptions[["sku", "actual_units", "absolute_error", "wape_pct",
                                   "bias_pct", "fallback_windows", "review_action"]],
        "All forecast metrics": metrics,
        "Data audit": data_audit,
        "SKU cohort": cohort,
    }
    snapshot = {name: json.loads(frame.to_json(orient="split", index=False)) for name, frame in sheets.items()}
    snapshot["selected_model"] = winner
    snapshot["sku_count"] = len(cohort)
    destination.write_text(json.dumps(snapshot), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("prepared", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    export_snapshot(args.prepared, args.results, args.destination)
