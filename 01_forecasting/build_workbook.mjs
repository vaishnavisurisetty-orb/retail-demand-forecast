import fs from "node:fs/promises";
import path from "node:path";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const [snapshotPath, outputPath, previewPath] = process.argv.slice(2);
const snapshot = JSON.parse(await fs.readFile(snapshotPath, "utf8"));
const book = Workbook.create();
const font = "Helvetica Neue";

const sheets = {
  "Forecast review": "14-day forecast accuracy on holdout",
  "Replenishment": "Weekly replenishment scenarios",
  "SKU review": "SKU forecast exceptions",
  "All forecast metrics": "Forecast results by horizon and split",
  "Data audit": "Retail transaction extraction",
  "SKU cohort": "SKU selection before validation",
};

for (const [name, title] of Object.entries(sheets)) {
  const { columns, data } = snapshot[name];
  const sheet = book.worksheets.add(name);
  sheet.showGridLines = false;
  sheet.getRange("A:A").format.columnWidth = 2;
  const header = sheet.getRangeByIndexes(1, 1, 1, columns.length);
  header.format.borders = { bottom: { style: "thin", color: "#BAC6D0" } };
  header.format.rowHeight = 24;
  sheet.getRange("B2").values = [[title]];
  sheet.getRange("B2").format.font = { name: font, size: 14, bold: true, color: "#162C3D" };
  sheet.getRange("B3").values = [[name]];
  sheet.getRange("B3").format.font = { name: font, size: 10, color: "#536675" };

  if (name === "Forecast review") {
    const selected = data.find((row) => row[0] === snapshot.selected_model);
    const baseline = data.find((row) => row[0] === "Seasonal naive");
    const message = `${selected[0]} was selected on validation. Holdout WAPE was ${selected[1].toFixed(2)}% versus ${baseline[1].toFixed(2)}% for seasonal naive.`;
    const note = sheet.getRange("B5:E5");
    note.merge();
    note.values = [[message]];
    note.format.wrapText = true;
    note.format.rowHeight = 29;
    sheet.getRange("B6:E6").merge();
    sheet.getRange("B6").values = [[`${snapshot.sku_count} active UK merchandise SKUs. Positive sales are a proxy for demand.`]];
  }

  const labels = columns.map((name) =>
    name.replaceAll("_", " ").replace(/\b(wape|sku|pct)\b/g, (s) => s === "pct" ? "(%)" : s.toUpperCase())
      .replace(/^./, (c) => c.toUpperCase()));
  const tableRange = sheet.getRangeByIndexes(7, 1, data.length + 1, columns.length);
  tableRange.values = [labels, ...data];
  tableRange.format.font = { name: font, size: 10, color: "#162C3D" };
  tableRange.format.verticalAlignment = "center";
  tableRange.format.rowHeight = 14;
  tableRange.getRow(0).format.rowHeight = 23;
  const table = sheet.tables.add(tableRange, true, `Retail${name.replaceAll(" ", "")}`);
  table.style = "TableStyleLight1";
  table.showFilterButton = true;
  sheet.freezePanes.freezeRows(8);
  columns.forEach((column, index) => {
    const cells = sheet.getRangeByIndexes(7, index + 1, data.length + 1, 1);
    const dataWidth = Math.max(...data.map((row) => String(row[index] ?? "").length));
    const displayedWidth = /_pct$|avg_/.test(column) ? 10 : dataWidth;
    cells.format.columnWidth = Math.max(14, labels[index].length + 5, displayedWidth + 4);
    if (column.endsWith("_pct")) cells.setNumberFormat('0.00"%"');
    else if (column.startsWith("avg_")) cells.setNumberFormat("0.00");
    else if (data.every((row) => typeof row[index] === "number")) cells.setNumberFormat("#,##0");
  });

  if (name === "Forecast review") {
    const chart = sheet.charts.add("bar", sheet.getRange("B8:C13"));
    chart.title = "14-day WAPE on holdout (%)";
    chart.hasLegend = false;
    chart.series.items[0].fill = "#31687F";
    chart.setPosition("B16", "G31");
  }

  if (name === "Data audit") {
    sheet.getRange("B5:C5").merge();
    sheet.getRange("B5").values = [["Chen (2012), Online Retail II · doi.org/10.24432/C5CG6D"]];
  }
}

book.recalculate();
await fs.mkdir(path.dirname(outputPath), { recursive: true });
const xlsx = await SpreadsheetFile.exportXlsx(book);
await xlsx.save(outputPath);
if (previewPath) {
  const preview = await book.render({ sheetName: "Forecast review", range: "A1:G31", scale: 1.35 });
  await fs.writeFile(previewPath, new Uint8Array(await preview.arrayBuffer()));
}
