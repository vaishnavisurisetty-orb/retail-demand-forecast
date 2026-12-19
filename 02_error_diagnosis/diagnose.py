"""Trace forecast errors to SKU, week and observed invoice concentration."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

MODELS = ["ARIMA", "Seasonal naive", "Weekday mean"]
SHIPMENT_SHARE = 0.25


def invoice_totals(workbook, skus):
    sheets = []
    with pd.ExcelFile(workbook, engine="calamine") as source:
        for name in source.sheet_names:
            lines = source.parse(name, usecols=[0, 1, 3, 4, 5, 7])
            lines.columns = ["invoice", "sku", "units", "day", "price", "country"]
            for column in ("invoice", "sku"):
                lines[column] = lines[column].astype("string").str.strip().str.upper()
            keep = (
                lines["sku"].isin(skus) & lines["invoice"].str.fullmatch(r"[0-9]{6}", na=False)
                & lines["units"].gt(0) & lines["price"].gt(0) & lines["country"].eq("United Kingdom")
            )
            lines = lines.loc[keep, ["sku", "day", "invoice", "units"]].copy()
            lines["day"] = pd.to_datetime(lines["day"]).dt.normalize()
            sheets.append(lines)
    # Aggregate a SKU's quantity within each eligible invoice and sale date.
    return pd.concat(sheets).groupby(["sku", "day", "invoice"], as_index=False)["units"].sum()


def summarize(windows, by):
    sums = windows.groupby(by, as_index=False).agg(
        windows=("actual", "size"), actual_units=("actual", "sum"),
        signed_error=("error", "sum"), absolute_error=("absolute_error", "sum"),
        underforecast_windows=("error", lambda series: series.lt(0).sum()),
        gross_shortfall=("shortfall", "sum"),
    )
    denominator = sums["actual_units"].replace(0, np.nan)
    sums["bias_pct"] = sums["signed_error"] / denominator * 100
    sums["wape_pct"] = sums["absolute_error"] / denominator * 100
    return sums


def run(forecast_file, metric_file, workbook, output):
    output.mkdir(parents=True, exist_ok=True)
    all_forecasts = pd.read_csv(forecast_file, dtype={"sku": str}, parse_dates=["day", "origin"])
    holdout = all_forecasts.loc[all_forecasts["split"].eq("holdout") & all_forecasts["model"].isin(MODELS)]
    sales = invoice_totals(workbook, set(holdout["sku"]))
    expected = holdout[["sku", "day", "actual"]].drop_duplicates()
    check = expected.merge(
        sales.groupby(["sku", "day"], as_index=False)["units"].sum(),
        on=["sku", "day"], how="left", validate="one_to_one",
    )
    if not check["actual"].eq(check["units"].fillna(0)).all():
        raise ValueError("Invoice totals differ from the actuals in the saved forecasts.")

    # Size thresholds only use invoices observed before the earliest validation target.
    cutoff = all_forecasts.loc[all_forecasts["split"].eq("validation"), "origin"].min()
    history = sales[sales["day"].le(cutoff)]
    threshold = history.groupby("sku")["units"].quantile(0.95).rename("invoice_p95")
    sales = sales.join(threshold, on="sku", validate="many_to_one")
    if sales["invoice_p95"].isna().any():
        raise ValueError("A held-out SKU is missing its reference invoice threshold.")
    sales["invoice_excess"] = (sales["units"] - sales["invoice_p95"]).clip(lower=0)
    sales["above_p95"] = sales["units"].gt(sales["invoice_p95"])
    sales["week_start"] = sales["day"] - pd.to_timedelta(sales["day"].dt.weekday, unit="D")
    invoice_weeks = sales.groupby(["sku", "week_start"], as_index=False).agg(
        weekly_sales=("units", "sum"), largest_invoice_units=("units", "max"),
        above_p95_invoices=("above_p95", "sum"), invoice_excess_units=("invoice_excess", "sum"),
        invoice_p95=("invoice_p95", "first"),
    )
    invoice_weeks["largest_invoice_share"] = invoice_weeks["largest_invoice_units"] / invoice_weeks["weekly_sales"]
    invoice_weeks["flag_large_invoice"] = (
        invoice_weeks["largest_invoice_units"].gt(invoice_weeks["invoice_p95"])
        & invoice_weeks["largest_invoice_share"].ge(SHIPMENT_SHARE)
    )

    windows = []
    for horizon in (7, 14):
        scores = holdout[holdout["lead_day"].le(horizon)].groupby(["model", "sku", "origin"], as_index=False).agg(
            actual=("actual", "sum"), forecast=("forecast", "sum"),
        )
        scores["horizon"] = horizon
        scores["error"] = scores["forecast"] - scores["actual"]
        scores["absolute_error"] = scores["error"].abs()
        scores["shortfall"] = (-scores["error"]).clip(lower=0)
        windows.append(scores)
    scores = pd.concat(windows, ignore_index=True)
    overall = summarize(scores, ["model", "horizon"])
    metrics = pd.read_csv(metric_file)
    check = overall.merge(metrics[metrics["split"].eq("holdout")], on=["model", "horizon"], validate="one_to_one")
    for key in ("wape_pct", "bias_pct"):
        if len(check) != len(overall) or not np.allclose(check[f"{key}_x"], check[f"{key}_y"]):
            raise ValueError(f"Original holdout {key} failed reconciliation.")

    weekly = scores[scores["horizon"].eq(7)].copy()
    weekly["week_start"] = weekly["origin"] + pd.Timedelta(days=1)
    weekly["prior_week_start"] = weekly["week_start"] - pd.Timedelta(days=7)
    weekly = weekly.merge(invoice_weeks, on=["sku", "week_start"], how="left", validate="many_to_one")
    weekly = weekly.merge(
        invoice_weeks.add_prefix("prior_").rename(columns={"prior_sku": "sku"}), on=["sku", "prior_week_start"], how="left", validate="many_to_one",
    )
    if not weekly["weekly_sales"].fillna(0).eq(weekly["actual"]).all():
        raise ValueError("Weekly invoice totals fail reconciliation.")
    for column in ("flag_large_invoice", "prior_flag_large_invoice"):
        weekly[column] = weekly[column].eq(True)
    for prefix in ("", "prior_"):
        for measure in ("weekly_sales", "largest_invoice_units", "largest_invoice_share",
                        "above_p95_invoices", "invoice_excess_units"):
            column = prefix + measure
            weekly[column] = weekly[column].fillna(0)
    weekly["invoice_p95"] = weekly["sku"].map(threshold)
    weekly["prior_invoice_p95"] = weekly["invoice_p95"]

    for name, table in {
        "portfolio_metrics": overall,
        "sku_metrics": summarize(scores, ["model", "horizon", "sku"]),
        "weekly_metrics": summarize(weekly, ["model", "week_start"]),
        "invoice_flags": summarize(weekly, ["model", "flag_large_invoice", "prior_flag_large_invoice"]),
        "sku_week_detail": weekly.sort_values(["week_start", "sku", "model"]),
        "invoice_thresholds": threshold.reset_index(),
    }.items():
        table.to_csv(output / f"{name}.csv", index=False)
    print(f"Reconciled daily invoice totals for {len(expected):,} SKU-days and all model-level holdout metrics.")
    print(f"Scored {weekly['sku'].nunique()} SKUs across {weekly['week_start'].nunique()} nonoverlapping weeks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecasts", type=Path)
    parser.add_argument("metrics", type=Path)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.forecasts, args.metrics, args.workbook, args.output)
