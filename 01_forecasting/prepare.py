import argparse
from pathlib import Path
import sqlite3

import pandas as pd


COLUMNS = ["invoice", "stock_code", "quantity", "sold_at", "unit_price", "country"]


def extract(workbook, destination):
    destination.mkdir(parents=True, exist_ok=True)
    rows_per_sheet = {}
    with sqlite3.connect(":memory:") as db, pd.ExcelFile(workbook, engine="calamine") as source:
        for sheet in source.sheet_names:
            lines = source.parse(sheet, usecols=[0, 1, 3, 4, 5, 7])
            rows_per_sheet[sheet] = len(lines)
            lines.columns = COLUMNS
            for column in ("invoice", "stock_code"):
                lines[column] = lines[column].astype("string").str.strip().str.upper()
            lines["sold_at"] = pd.to_datetime(lines["sold_at"])
            lines.to_sql("transactions", db, if_exists="append", index=False, chunksize=20000)
        db.executescript(Path(__file__).with_name("prepare.sql").read_text())
        sales = pd.read_sql_query("SELECT * FROM daily_sales ORDER BY sku, day", db)
        sku_count = sales["sku"].nunique()
        if not sales["source_lines"].sum() or sales["units"].min() <= 0:
            raise ValueError("No valid positive sales were extracted.")
        audit = [
            *[(f"raw_lines_{sheet}", count) for sheet, count in rows_per_sheet.items()],
            ("raw_lines", sum(rows_per_sheet.values())),
            ("eligible_lines", sales["source_lines"].sum()),
            ("excluded_lines", sum(rows_per_sheet.values()) - sales["source_lines"].sum()),
            ("eligible_skus", sku_count),
            ("nonzero_sku_days", len(sales)),
            ("first_eligible_date", sales["day"].min()),
            ("last_eligible_date", sales["day"].max()),
        ]
    sales.to_csv(destination / "daily_sales.csv", index=False)
    pd.DataFrame(audit, columns=["metric", "value"]).to_csv(destination / "data_audit.csv", index=False)
    print(f"Extracted {len(sales):,} positive SKU-days from {sku_count:,} SKUs.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    extract(args.workbook, args.destination)
