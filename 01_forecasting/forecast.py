import argparse
from concurrent.futures import ProcessPoolExecutor
from math import ceil
from pathlib import Path
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tools.sm_exceptions import ConvergenceWarning


REVIEW_DAYS = 7
HORIZON = 14
VALIDATION_ORIGINS = 6
HOLDOUT_ORIGINS = 8
BASELINE = "Seasonal naive"
CANDIDATES = [BASELINE, "Weekday mean", "ARIMA", "SARIMA", "Calendar SARIMAX"]


def calendar_features(dates):
    radians = np.asarray((dates - pd.Timestamp("2000-01-01")).days) * (2 * np.pi / 365.25)
    return np.column_stack([np.sin(radians), np.cos(radians)])


def predict(history, future):
    values = history.to_numpy(dtype=float)
    seasonal_naive = np.resize(values[-7:], len(future))
    yield BASELINE, seasonal_naive, False
    yield "Weekday mean", np.resize(values[-28:].reshape(4, 7).mean(axis=0), len(future)), False
    for model in CANDIDATES[2:]:
        seasonal_order = (1, 0, 0, 7) if model != "ARIMA" else (0, 0, 0, 0)
        calendar = model == "Calendar SARIMAX"
        train_exog = calendar_features(history.index) if calendar else None
        future_exog = calendar_features(future) if calendar else None
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ConvergenceWarning)
                result = SARIMAX(
                    values, exog=train_exog, order=(1, 0, 1),
                    seasonal_order=seasonal_order, trend="c",
                ).fit(disp=False, maxiter=100)
            forecast = np.asarray(result.forecast(len(future), exog=future_exog))
            if not result.mle_retvals["converged"] or not np.isfinite(forecast).all():
                yield model, seasonal_naive, True
            else:
                yield model, np.maximum(0, forecast), False
        except (ValueError, np.linalg.LinAlgError, FloatingPointError):
            yield model, seasonal_naive, True


def backtest_sku(job):
    sku, sales, schedule = job
    rows = []
    for split, origin in schedule:
        future = pd.date_range(origin + pd.Timedelta(days=1), periods=HORIZON)
        history = sales.loc[:origin]
        if len(history) < 28 or not future.isin(sales.index).all():
            raise ValueError(f"Insufficient dates for {sku} at {origin}")
        for model, forecast, fallback in predict(history, future):
            rows.extend(zip(
                [sku] * HORIZON, [split] * HORIZON, [origin] * HORIZON, future,
                range(1, HORIZON + 1), [model] * HORIZON,
                sales.loc[future], forecast, [fallback] * HORIZON,
            ))
    return rows


def errors(forecasts, horizon):
    grouped = forecasts.loc[forecasts["lead_day"] <= horizon].groupby(
        ["split", "sku", "origin", "model"], as_index=False,
    ).agg(actual=("actual", "sum"), forecast=("forecast", "sum"), fallback=("fallback", "max"))
    grouped["error"] = grouped["forecast"] - grouped["actual"]
    grouped["absolute_error"] = grouped["error"].abs()
    grouped["horizon"] = horizon
    return grouped


def summarize(frame, keys):
    totals = frame.groupby(keys, as_index=False).agg(
        actual_units=("actual", "sum"),
        absolute_error=("absolute_error", "sum"),
        signed_error=("error", "sum"),
        fallback_windows=("fallback", "sum"),
        windows=("actual", "size"),
    )
    denominator = totals["actual_units"].replace(0, np.nan)
    totals["wape_pct"] = 100 * totals["absolute_error"] / denominator
    totals["bias_pct"] = 100 * totals["signed_error"] / denominator
    return totals


def run(prepared, output, cohort_size, workers):
    output.mkdir(parents=True, exist_ok=True)
    daily = pd.read_csv(prepared, dtype={"sku": str}, parse_dates=["day"])
    # Sunday origins. Drop the trailing partial week and count back from the
    # last origin with 14 days of actuals. Validation targets end at or before
    # the first holdout origin so selection never sees holdout targets.
    last_sunday = daily["day"].max() - pd.Timedelta(days=(daily["day"].max().weekday() + 1) % 7)
    last_origin = last_sunday - pd.Timedelta(days=HORIZON)
    holdout = pd.date_range(end=last_origin, periods=HOLDOUT_ORIGINS, freq="W-SUN")
    validation_end = holdout[0] - pd.Timedelta(days=HORIZON)
    validation = pd.date_range(end=validation_end, periods=VALIDATION_ORIGINS, freq="W-SUN")
    schedule = [("validation", day) for day in validation] + [("holdout", day) for day in holdout]

    # Select SKUs using only the 180 days through the first validation origin.
    recent = daily[daily["day"].between(validation[0] - pd.Timedelta(days=179), validation[0])]
    cohort = recent.groupby("sku", as_index=False).agg(
        units=("units", "sum"), selling_days=("day", "nunique"),
    )
    cohort = (cohort[cohort["selling_days"] >= 60]
              .sort_values(["units", "sku"], ascending=[False, True]).head(cohort_size))
    if len(cohort) < cohort_size:
        raise ValueError(f"Only {len(cohort)} SKUs qualify for the requested cohort.")
    cohort["selection_end"] = validation[0]

    actuals = daily[daily["sku"].isin(cohort["sku"])].pivot(index="day", columns="sku", values="units")
    actuals = actuals.reindex(pd.date_range(daily["day"].min(), last_sunday)).fillna(0).astype(int)
    actuals.index.name = "day"
    jobs = [(sku, actuals[sku], schedule) for sku in cohort["sku"]]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(backtest_sku, jobs))

    forecasts = pd.DataFrame(
        [row for batch in results for row in batch],
        columns=["sku", "split", "origin", "day", "lead_day", "model", "actual", "forecast", "fallback"],
    )
    by_origin = pd.concat([errors(forecasts, horizon) for horizon in (7, HORIZON)], ignore_index=True)
    metrics = summarize(by_origin, ["split", "horizon", "model"])
    validation_metrics = metrics.query("split == 'validation' and horizon == @HORIZON")
    champion = validation_metrics.sort_values(["wape_pct", "model"]).iloc[0]["model"]
    metrics["selected_on_validation"] = metrics["model"].eq(champion)
    sku_metrics = summarize(by_origin, ["split", "horizon", "sku", "model"])

    scenario_results = simulate_policy(forecasts, actuals, champion)
    forecast_outputs = {
        "cohort": cohort, "forecasts": forecasts, "forecast_metrics": metrics,
        "sku_metrics": sku_metrics, "policy_simulation": scenario_results,
    }
    for name, frame in forecast_outputs.items():
        frame.to_csv(output / f"{name}.csv", index=False)
    print(metrics.round(2).to_string(index=False), flush=True)
    print(scenario_results.round(2).to_string(index=False), flush=True)


def simulate_policy(forecasts, actuals, champion):
    holdout = forecasts.query("split == 'holdout'")
    first_day = holdout["origin"].min() + pd.Timedelta(days=1)
    last_day = holdout["origin"].max() + pd.Timedelta(days=REVIEW_DAYS)
    days = pd.date_range(first_day, last_day)
    # Simulated stock starts from the same trailing two weeks for all policies.
    starting_stock = actuals.loc[:first_day - pd.Timedelta(days=1)].tail(14).sum()
    models = list(dict.fromkeys([BASELINE, champion]))
    # A different forecast can provide a useful stress test if the baseline wins.
    if champion == BASELINE:
        models.append("Weekday mean")
    rows = []
    for model in models:
        model_forecasts = holdout[holdout["model"] == model]
        for lead_time in (3, 7):
            for buffer in (0, 0.25, 0.5):
                targets = (model_forecasts[model_forecasts["lead_day"] <= REVIEW_DAYS + lead_time]
                           .groupby(["sku", "origin"])["forecast"].sum())
                demand = served = stockout_days = on_hand_sum = 0
                for sku in actuals.columns:
                    stock = int(starting_stock[sku])
                    arrivals = {}
                    for day in days:
                        stock += arrivals.pop(day, 0)
                        origin = day - pd.Timedelta(days=1)
                        key = (sku, origin)
                        if key in targets:
                            target = ceil(targets.loc[key] * (1 + buffer))
                            order = max(0, target - stock - sum(arrivals.values()))
                            arrival = day + pd.Timedelta(days=lead_time)
                            arrivals[arrival] = arrivals.get(arrival, 0) + order
                        requested = int(actuals.at[day, sku])
                        shipped = min(stock, requested)
                        stock -= shipped
                        demand += requested
                        served += shipped
                        stockout_days += int(shipped < requested)
                        on_hand_sum += stock
                rows.append({
                    "model": model, "lead_time_days": lead_time, "buffer_pct": 100 * buffer,
                    "demand_proxy_units": demand, "served_units": served, "unserved_units": demand - served,
                    "fill_rate_pct": 100 * served / demand, "sku_days_with_unserved_units": stockout_days,
                    "avg_end_of_day_units_per_sku": on_hand_sum / (len(days) * len(actuals.columns)),
                    "start": first_day, "end": last_day,
                    "selection": "Validation winner" if model == champion else "Comparison",
                })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--skus", type=int, default=20)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    run(args.daily_sales, args.output, args.skus, args.workers)
