import csv
import html
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
INPUT_FILE = (
    PROJECT_ROOT / "data" / "processed" / "sqlite_mart.csv"
)
OUTPUT_FILE = (
    PROJECT_ROOT / "reports" / "charts" / "arbitrage_dashboard.html"
)
VALIDATED_FILE = (
    PROJECT_ROOT / "data" / "processed" / "validated_sensor_readings.csv"
)
REJECTED_FILE = (
    PROJECT_ROOT / "data" / "processed" / "rejected_sensor_readings.csv"
)

def count_csv_rows(path):
    with path.open("r", newline="", encoding="utf-8") as file:
        return sum(1 for _ in csv.DictReader(file))

valid_readings = count_csv_rows(VALIDATED_FILE)
rejected_readings = count_csv_rows(REJECTED_FILE)
with INPUT_FILE.open("r", newline="", encoding="utf-8") as file:
    recommendations = list(csv.DictReader(file))

if not recommendations:
    raise SystemExit("No recommendation rows found.")

total_uplift = sum(
    float(row["net_reroute_uplift"]) for row in recommendations
)
RISK_THRESHOLD_PCT = float(
    os.environ.get("ATMOSYNC_RISK_THRESHOLD_PCT", "50")
)
high_risk_count = sum(
    float(row["avg_temperature_risk_pct"]) >= RISK_THRESHOLD_PCT
    for row in recommendations
)
max_uplift = max(
    float(row["net_reroute_uplift"]) for row in recommendations
)
total_events = sum(int(row["event_count"]) for row in recommendations)

avg_temperature = (
    sum(
        float(row["avg_temperature_c"]) * int(row["event_count"])
        for row in recommendations
    ) / total_events
    if total_events else 0
)

avg_humidity = (
    sum(
        float(row["avg_humidity_pct"]) * int(row["event_count"])
        for row in recommendations
    ) / total_events
    if total_events else 0
)
table_rows = []

for row in recommendations:
    uplift = float(row["net_reroute_uplift"])
    risk = float(row["avg_temperature_risk_pct"])
    bar_width = max(0, uplift / max(max_uplift, 1) * 100)

    table_rows.append(
        "<tr>"
        f"<td>{html.escape(row['container_id'])}</td>"
        f"<td>{html.escape(row['commodity'])}</td>"
        f"<td>{float(row['avg_temperature_c']):.2f} °C</td>"
        f"<td>{float(row['avg_humidity_pct']):.2f}%</td>"
        f"<td>{html.escape(row['alternate_market'])}</td>"
        f"<td>{risk:.2f}%</td>"
        f"<td>₹{uplift:,.0f}"
        f'<div class="bar"><span style="width:{bar_width:.1f}%"></span></div>'
        "</td>"
        f"<td>{html.escape(row['recommendation'])}</td>"
        "</tr>"
    )

page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AtmoSync Arbitrage Dashboard</title>
<style>
body {{ margin:0; padding:32px; background:#101827; color:#eef4f8;
       font:16px Arial,sans-serif; }}
main {{ max-width:1050px; margin:auto; }}
h1 {{ color:#54d6b1; }}
.note {{ color:#b2c0cf; }}
.cards {{ display:flex; gap:16px; margin:24px 0; flex-wrap:wrap; }}
.card {{ background:#1b293a; padding:18px 22px; border-radius:12px;
         min-width:210px; }}
.card span {{ display:block; color:#b2c0cf; font-size:14px; }}
.card strong {{ display:block; margin-top:8px; font-size:24px; }}
table {{ width:100%; border-collapse:collapse; background:#1b293a; }}
th,td {{ padding:14px; border-bottom:1px solid #344458; text-align:left; }}
th {{ color:#54d6b1; }}
.bar {{ height:7px; background:#344458; margin-top:7px; border-radius:5px; }}
.bar span {{ display:block; height:100%; background:#54d6b1; border-radius:5px; }}
</style>
</head>
<body>
<main>
<h1>AtmoSync · Reroute Opportunities</h1>
<p class="note">Synthetic demo data. High-risk threshold: {RISK_THRESHOLD_PCT:g}%.</p>
<div class="cards">
  <div class="card"><span>Containers</span><strong>{len(recommendations)}</strong></div>
  <div class="card"><span>High demo-risk containers</span><strong>{high_risk_count}</strong></div>
  <div class="card"><span>Total estimated uplift</span><strong>₹{total_uplift:,.0f}</strong></div>
  <div class="card"><span>Sensor events</span><strong>{total_events:,}</strong></div>
  <div class="card"><span>Valid readings</span><strong>{valid_readings:,}</strong></div>
  <div class="card"><span>Rejected readings</span><strong>{rejected_readings:,}</strong></div>
  <div class="card"><span>Weighted avg temperature</span><strong>{avg_temperature:.2f} °C</strong></div>
  <div class="card"><span>Weighted avg humidity</span><strong>{avg_humidity:.2f}%</strong></div>
</div>
<label for="containerSearch">Filter by container or commodity:</label>
<input id="containerSearch" type="search" placeholder="Try CONT_002 or Grapes">
<label for="recommendationFilter">Filter by recommendation:</label>
<select id="recommendationFilter">
  <option value="">All recommendations</option>
  <option value="Reroute candidate">Reroute candidate</option>
  <option value="Review alternate market">Review alternate market</option>
  <option value="High risk: expedite">High risk: expedite</option>
  <option value="Continue planned route">Continue planned route</option>
</select>
<button id="exportCsv" type="button">Download visible rows as CSV</button>
<table>
<thead><tr>
<th>Container</th><th>Commodity</th><th>Avg temp</th>
<th>Avg humidity</th><th>Alternate market</th>
<th>Temp risk</th><th>Net uplift</th><th>Recommendation</th>
</tr></thead>
<tbody>{''.join(table_rows)}</tbody>
</table>
</main>
<script>
document.getElementById("containerSearch").addEventListener("input", function () {{
    const query = this.value.toLowerCase().trim();
    document.querySelectorAll("tbody tr").forEach(function (row) {{
        const searchable = row.cells[0].textContent + " " + row.cells[1].textContent;
        row.hidden = !searchable.toLowerCase().includes(query);
    }});
}});
</script>
<script>
const searchBox = document.getElementById("containerSearch");
const recommendationFilter = document.getElementById("recommendationFilter");

function applyFilters() {{
    const query = searchBox.value.toLowerCase().trim();
    const selectedRecommendation = recommendationFilter.value;

    document.querySelectorAll("tbody tr").forEach(function (row) {{
        const searchText =
            (row.cells[0].textContent + " " + row.cells[1].textContent).toLowerCase();
        const recommendation = row.cells[7].textContent.trim();

        const matchesSearch = searchText.includes(query);
        const matchesRecommendation =
            !selectedRecommendation || recommendation === selectedRecommendation;

        row.hidden = !(matchesSearch && matchesRecommendation);
    }});
}}

searchBox.addEventListener("input", applyFilters);
recommendationFilter.addEventListener("change", applyFilters);
</script>

<script>
document.getElementById("exportCsv").addEventListener("click", function () {{
    const headers = Array.from(document.querySelectorAll("table thead th"))
        .map(function (cell) {{ return cell.textContent.trim(); }});

    const visibleRows = Array.from(document.querySelectorAll("table tbody tr"))
        .filter(function (row) {{ return !row.hidden; }});

    const csvRows = [
        headers,
        ...visibleRows.map(function (row) {{
            return Array.from(row.cells).map(function (cell) {{
                return cell.textContent.trim();
            }});
        }})
    ];

    const csvContent = csvRows.map(function (row) {{
        return row.map(function (value) {{
            return '"' + value.replace(/"/g, '""') + '"';
        }}).join(",");
    }}).join(String.fromCharCode(13, 10));

    const blob = new Blob([csvContent], {{ type: "text/csv;charset=utf-8;" }});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "atmosync_filtered_recommendations.csv";
    link.click();
    URL.revokeObjectURL(link.href);
}});
</script>
</body>
</html>
"""

OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_FILE.write_text(page, encoding="utf-8")
print(f"Dashboard saved: {OUTPUT_FILE}")
