"""Portable six-sheet workbook export from report_data.py JSON.
Usage: python 01_forecasting/build_workbook.py SNAPSHOT OUTPUT.xlsx
Requires openpyxl. Original workbook snapshots remain unchanged.
"""
import argparse
import json
import re
from pathlib import Path
from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

SHEETS = {
    "Forecast review": "14-day forecast accuracy on holdout",
    "Replenishment": "Weekly replenishment scenarios",
    "SKU review": "SKU forecast exceptions",
    "All forecast metrics": "Forecast results by horizon and split",
    "Data audit": "Retail transaction extraction",
    "SKU cohort": "SKU selection before validation",
}

def label(name):
    s = re.sub(r"\b(wape|sku|pct)\b", lambda m: "(%)" if m.group() == "pct" else m.group().upper(), name.replace("_", " "))
    return s[:1].upper() + s[1:]


def put(ws, row, col, value):
    cell = ws.cell(row, col, value)
    if isinstance(value, str):
        cell.data_type = "s"  # preserve literal source strings, not formulas
    return cell

def build(snapshot, output):
    wb = Workbook()
    wb.remove(wb.active)
    for name, title in SHEETS.items():
        columns, data = snapshot[name]["columns"], snapshot[name]["data"]
        if not columns or not data or any(len(r) != len(columns) for r in data):
            raise ValueError(f"Invalid snapshot table: {name}")
        ws = wb.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.column_dimensions["A"].width = 2
        ws["B2"] = title
        ws["B2"].font = Font(name="Calibri", size=14, bold=True, color="162C3D")
        ws["B3"] = name
        ws["B3"].font = Font(name="Calibri", size=10, color="536675")
        if name == "Forecast review":
            selected = next(r for r in data if r[0] == snapshot["selected_model"])
            baseline = next(r for r in data if r[0] == "Seasonal naive")
            ws.merge_cells("B5:E5")
            ws["B5"] = f"{selected[0]} was selected on validation. Holdout WAPE was {selected[1]:.2f}% versus {baseline[1]:.2f}% for seasonal naive."
            ws["B5"].alignment = Alignment(wrap_text=True, vertical="center")
            ws.row_dimensions[5].height = 32
            ws.merge_cells("B6:E6")
            ws["B6"] = f'{snapshot["sku_count"]} active UK merchandise SKUs. Positive sales are a proxy for demand.'
            ws["B6"].alignment = Alignment(wrap_text=True)
            ws.row_dimensions[6].height = 30
        if name == "Data audit":
            ws.merge_cells("B5:C5")
            ws["B5"] = "Chen (2012), Online Retail II · https://doi.org/10.24432/C5CG6D"
            ws["B5"].alignment = Alignment(wrap_text=True)
            ws.row_dimensions[5].height = 32
        labels = [label(c) for c in columns]
        for j, title_text in enumerate(labels, 2):
            cell = put(ws, 8, j, title_text)
            cell.font = Font(name="Calibri", size=10, bold=True, color="162C3D")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.row_dimensions[8].height = 32
        for i, row in enumerate(data, 9):
            for j, value in enumerate(row, 2):
                cell = put(ws, i, j, value)
                cell.font = Font(name="Calibri", size=10, color="162C3D")
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                col = columns[j-2]
                if col.endswith("_pct"):
                    cell.number_format = '0.00"%"'
                elif col.startswith("avg_"):
                    cell.number_format = "#,##0.00"
                elif isinstance(value, (int,float)) and not isinstance(value, bool):
                    cell.number_format = "#,##0.00" if isinstance(value,float) else "#,##0"
        for j, col in enumerate(columns, 2):
            vals = [r[j-2] for r in data]
            width = 10 if col.endswith("_pct") or col.startswith("avg_") else max(len(str(v or "")) for v in vals)
            ws.column_dimensions[get_column_letter(j)].width = min(42, max(14, len(labels[j-2])+5, width+4))
        table = Table(displayName="Retail"+name.replace(" ",""), ref=f"B8:{get_column_letter(len(columns)+1)}{8+len(data)}")
        table.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showFirstColumn=False, showLastColumn=False, showRowStripes=True, showColumnStripes=False)
        ws.add_table(table)
        ws.freeze_panes = "A9"
        if name == "Forecast review":
            chart = BarChart()
            chart.type = "bar"
            chart.title = "14-day WAPE on holdout (%)"
            chart.add_data(Reference(ws, min_col=3, min_row=8, max_row=8+len(data)), titles_from_data=True)
            chart.set_categories(Reference(ws, min_col=2, min_row=9, max_row=8+len(data)))
            chart.legend = None
            chart.series[0].graphicalProperties.solidFill = "31687F"
            chart.width, chart.height = 20, 9
            ws.add_chart(chart, f"B{max(16,10+len(data))}")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output)

def validate(snapshot, output):
    wb = load_workbook(output)
    if wb.sheetnames != list(SHEETS):
        raise AssertionError("Sheet order mismatch")
    count = 0
    for name in SHEETS:
        ws = wb[name]
        columns, data = snapshot[name]["columns"], snapshot[name]["data"]
        assert ws.freeze_panes == "A9", name
        assert len(ws.tables) == 1, name
        assert next(iter(ws.tables.values())).ref == f"B8:{get_column_letter(len(columns)+1)}{8+len(data)}", name
        assert [ws.cell(8,j).value for j in range(2,len(columns)+2)] == [label(c) for c in columns], name
        for i,row in enumerate(data,9):
            for j,expected in enumerate(row,2):
                actual = ws.cell(i,j).value
                if isinstance(expected,(int,float)) and not isinstance(expected,bool):
                    assert isinstance(actual,(int,float)) and not isinstance(actual,bool) and abs(actual-expected) <= 1e-10*max(1,abs(expected)), (name,i,j,actual,expected)
                else:
                    assert actual == expected and type(actual) is type(expected), (name,i,j,actual,expected)
                count += 1
    assert len(wb["Forecast review"]._charts) == 1
    print(f"PASS: six sheets, {count} source cells, six tables, freeze panes and forecast chart verified.")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8-sig"))
    build(snapshot,args.output)
    validate(snapshot,args.output)
