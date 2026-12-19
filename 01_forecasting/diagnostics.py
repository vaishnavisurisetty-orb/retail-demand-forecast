import argparse
from pathlib import Path

import pandas as pd
from statsmodels.tsa.stattools import acf, adfuller, pacf


def inspect_training(daily_sales, cohort_path, destination):
    cohort = pd.read_csv(cohort_path, dtype={"sku": str}, parse_dates=["selection_end"])
    cutoff = cohort["selection_end"].iat[0]
    sales = pd.read_csv(daily_sales, dtype={"sku": str}, parse_dates=["day"])
    training = sales[sales["sku"].isin(cohort["sku"]) & sales["day"].le(cutoff)]
    panel = training.pivot(index="day", columns="sku", values="units")
    panel = panel.reindex(pd.date_range(sales["day"].min(), cutoff)).fillna(0)
    series = {"cohort_total": panel.sum(axis=1)}
    for sku in cohort["sku"].head(3):
        series[sku] = panel[sku]

    stationarity = []
    correlations = []
    for name, values in series.items():
        statistic, p_value, used_lags, nobs, *_ = adfuller(values, autolag="AIC")
        stationarity.append((name, cutoff, statistic, p_value, used_lags, nobs))
        for lag, (autocorr, partial_autocorr) in enumerate(zip(acf(values, nlags=28), pacf(values, nlags=28))):
            correlations.append((name, cutoff, lag, autocorr, partial_autocorr))
    pd.DataFrame(
        stationarity, columns=["series", "training_end", "adf_statistic", "adf_p_value", "lags", "observations"],
    ).to_csv(destination / "stationarity.csv", index=False)
    pd.DataFrame(
        correlations, columns=["series", "training_end", "lag", "acf", "pacf"],
    ).to_csv(destination / "autocorrelation.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("daily_sales", type=Path)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    inspect_training(args.daily_sales, args.results / "cohort.csv", args.results)
