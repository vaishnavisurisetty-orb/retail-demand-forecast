"""Build origin-dated training features from reconciled UCI retail sales."""
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
import pandas as pd

HORIZONS = (7, 14)
BULK_UNITS = 24


def transactions(workbook, daily):
    frames = []
    with pd.ExcelFile(workbook, engine="calamine") as source:
        for sheet in source.sheet_names:
            lines = source.parse(sheet, usecols=[0, 1, 3, 4, 5, 7])
            lines.columns = ["invoice", "sku", "units", "day", "price", "country"]
            for key in ("invoice", "sku"):
                lines[key] = lines[key].astype("string").str.strip().str.upper()
            eligible = (
                lines["sku"].isin(daily["sku"]) & lines["invoice"].str.fullmatch(r"[0-9]{6}", na=False)
                & lines["country"].eq("United Kingdom") & lines["units"].gt(0) & lines["price"].gt(0)
                & lines["day"].notna()
            )
            data = lines.loc[eligible, ["sku", "day", "invoice", "units", "price"]].copy()
            data["day"] = pd.to_datetime(data["day"]).dt.normalize()
            data["revenue"] = data["units"] * data["price"]
            frames.append(data.drop(columns="price"))
    orders = pd.concat(frames).groupby(["day", "sku", "invoice"], as_index=False).agg(
        units=("units", "sum"), revenue=("revenue", "sum"),
    )
    totals = orders.assign(bulk=orders["units"].ge(BULK_UNITS)).groupby(
        ["day", "sku"], as_index=False,
    ).agg(units=("units", "sum"), revenue=("revenue", "sum"),
          orders=("invoice", "size"), bulk=("bulk", "sum"))
    check = daily.merge(totals[["day", "sku", "units"]], on=["day", "sku"],
                        how="outer", validate="one_to_one", indicator=True)
    if not check["_merge"].eq("both").all() or not check["units_x"].eq(check["units_y"]).all():
        raise ValueError("Transaction-derived units do not match the Phase 1 sales panel.")
    return totals


def build(daily, txn, output):
    dates = pd.date_range(daily["day"].min(), daily["day"].max())
    skus = sorted(daily["sku"].unique())
    origins = dates[(dates.weekday == 6) & (dates >= dates[55])]
    index = pd.MultiIndex.from_product([origins, skus], names=["origin", "sku"])
    features = pd.DataFrame(index=index)
    days = np.arange(len(dates))[:, None]

    def matrix(name, dtype):
        return txn.pivot(index="day", columns="sku", values=name).reindex(
            index=dates, columns=skus,
        ).fillna(0).astype(dtype)

    def add(name, frame):
        features[name] = frame.loc[origins].to_numpy(dtype=np.float32).ravel()

    units = matrix("units", "int32")
    presence = units.gt(0)
    for lag in (1, 7, 14, 28):
        # Day 1 is the forecast origin close, one day before the forecast begins.
        add(f"sales_lag_{lag}", units.shift(lag - 1))
    for window in (7, 14, 28):
        history = units.rolling(window)
        add(f"mean_{window}", history.mean())
        add(f"median_{window}", history.median())
        add(f"std_{window}", history.std(ddof=0))
    add("zero_day_share_28", 1 - presence.rolling(28).mean())
    last = np.maximum.accumulate(np.where(presence.to_numpy(), days, -1), axis=0)
    add("days_since_sale", pd.DataFrame(np.where(last >= 0, days - last, np.nan),
                                        index=dates, columns=skus))
    selling_days = presence.rolling(180, min_periods=1).sum()
    add("selling_days_180", selling_days)
    add("units_180", units.rolling(180, min_periods=1).sum())
    add("sku_age_days", presence.cumsum().gt(0).cumsum())
    add("orders_28", matrix("orders", "int32").rolling(28).sum())
    volume_28 = units.rolling(28).sum()
    orders_28 = matrix("orders", "int32").rolling(28).sum()
    add("mean_order_quantity_28", volume_28 / orders_28.where(orders_28 > 0))
    add("bulk_order_share_28", matrix("bulk", "int32").rolling(28).sum() /
        orders_28.where(orders_28 > 0))
    revenue = matrix("revenue", "float32")
    add("weighted_unit_price_28", revenue.rolling(28).sum() / volume_28.where(volume_28 > 0))

    # ABC is the historical revenue share before the SKU in a stable ranking.
    # XYZ uses the coefficient of variation of daily observed sales, including zeros.
    trailing_value = revenue.loc[:origins.max()].rolling(180, min_periods=1).sum().loc[origins].to_numpy()
    ranking = np.argsort(-trailing_value, axis=1, kind="stable")
    ordered_value = np.take_along_axis(trailing_value, ranking, axis=1)
    prior_share = (np.cumsum(ordered_value, axis=1) - ordered_value) / ordered_value.sum(axis=1)[:, None]
    ordered_abc = np.where(ordered_value == 0, 2, np.where(prior_share < .8, 0, np.where(prior_share < .95, 1, 2)))
    abc = np.empty_like(ordered_abc)
    np.put_along_axis(abc, ranking, ordered_abc, axis=1)
    features["abc_revenue_tier"] = abc.ravel().astype("float32")
    mean_56 = units.rolling(56).mean()
    cv = units.rolling(56).std(ddof=0) / mean_56.where(mean_56 > 0)
    add("cv_56", cv)
    features["xyz_variability_tier"] = np.where(features["cv_56"].le(.5), 0,
                                                np.where(features["cv_56"].le(1), 1, 2)).astype("float32")

    next_monday = origins + pd.Timedelta(days=1)
    angle = 2 * np.pi * next_monday.dayofyear.to_numpy() / 365.25
    for name, values in {
        "season_sin": np.sin(angle), "season_cos": np.cos(angle),
        "forecast_month": next_monday.month, "iso_week": next_monday.isocalendar().week.to_numpy(),
    }.items():
        features[name] = np.repeat(values, len(skus)).astype("float32")
    for horizon in HORIZONS:
        add(f"target_{horizon}", units.rolling(horizon).sum().shift(-horizon))
    features["eligible_training"] = features["selling_days_180"].ge(5) & features["sku_age_days"].ge(28)
    features.reset_index().to_parquet(output, index=False)
    return features


def load_or_build(daily_file, workbook, cache):
    daily = pd.read_csv(daily_file, dtype={"sku": str}, parse_dates=["day"])
    metadata = cache.with_suffix(cache.suffix + ".json")
    input_hashes = {}
    for label, path in {"daily_sales": daily_file, "workbook": workbook, "feature_code": Path(__file__)}.items():
        with path.open("rb") as stream:
            input_hashes[label] = file_digest(stream, "sha256").hexdigest()
    if cache.is_file() and metadata.is_file() and json.loads(metadata.read_text()) == input_hashes:
        panel = pd.read_parquet(cache).set_index(["origin", "sku"])
    else:
        metadata.unlink(missing_ok=True)
        panel = build(daily, transactions(workbook, daily), cache)
        metadata.write_text(json.dumps(input_hashes, indent=2) + "\n")
    return daily, panel
