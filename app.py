
import os
import io
import json
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.utils
from flask import Flask, request, render_template_string, send_file, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "insightboard_friend_2026"

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

last_data = None
dataset_name = "Demo Dataset"


def demo_data():
    np.random.seed(42)

    dates = pd.date_range("2026-01-01", periods=30)

    return pd.DataFrame({
        "Date": dates,
        "Category": np.random.choice(
            ["Technology", "Food", "Clothing", "Electronics"],
            30
        ),
        "Product": np.random.choice(
            ["Laptop", "Phone", "Watch", "Headphones", "Tablet"],
            30
        ),
        "Revenue": np.random.randint(1000, 15000, 30),
        "Profit": np.random.randint(200, 5000, 30),
        "Customers": np.random.randint(10, 150, 30)
    })


def analyze_data(df):
    df = df.copy()

    rows = len(df)
    columns = len(df.columns)
    missing = int(df.isnull().sum().sum())
    duplicates = int(df.duplicated().sum())

    numeric_columns = df.select_dtypes(
        include=np.number
    ).columns.tolist()

    categorical_columns = df.select_dtypes(
        include=["object", "category"]
    ).columns.tolist()

    date_columns = []

    for column in df.columns:
        if column not in numeric_columns:
            converted = pd.to_datetime(
                df[column], errors="coerce"
            )
            if converted.notna().sum() > 0 and converted.notna().mean() > 0.7:
                date_columns.append(column)

    quality_score = 100

    if rows > 0 and columns > 0:
        quality_score = (
            100
            - (missing / (rows * columns) * 50)
            - (duplicates / rows * 50)
        )

    quality_score = round(max(0, quality_score), 2)

    return {
        "rows": rows,
        "columns": columns,
        "missing": missing,
        "duplicates": duplicates,
        "quality": quality_score,
        "numeric": numeric_columns,
        "categorical": categorical_columns,
        "dates": date_columns
    }


def make_dashboard(df, filename="Demo Dataset"):
    global last_data, dataset_name

    last_data = df.copy()
    dataset_name = filename

    stats = analyze_data(df)

    numeric = stats["numeric"]
    categorical = stats["categorical"]
    dates = stats["dates"]

    # Main numeric metric
    primary_metric = numeric[0] if numeric else None

    total_value = (
        float(df[primary_metric].sum())
        if primary_metric else 0
    )

    average_value = (
        float(df[primary_metric].mean())
        if primary_metric else 0
    )

    # Numeric chart
    if numeric:
        chart_column = numeric[0]
        chart_data = df[[chart_column]].dropna().head(30)

        fig_bar = px.bar(
            chart_data,
            y=chart_column,
            title=f"{chart_column} Analysis",
            template="plotly_white"
        )
    else:
        fig_bar = px.bar(
            x=["No numeric data"],
            y=[0],
            title="Numeric Analysis",
            template="plotly_white"
        )

    # Category chart
    if categorical:
        category_column = categorical[0]

        category_data = (
            df[category_column]
            .fillna("Missing")
            .astype(str)
            .value_counts()
            .reset_index()
        )

        category_data.columns = ["Category", "Count"]

        fig_pie = px.pie(
            category_data,
            names="Category",
            values="Count",
            title=f"{category_column} Distribution",
            hole=0.4
        )
    else:
        fig_pie = px.pie(
            names=["No categories"],
            values=[1],
            title="Category Distribution",
            hole=0.4
        )

    # Trend chart
    if dates and numeric:
        date_column = dates[0]
        value_column = numeric[0]

        trend_df = df.copy()
        trend_df[date_column] = pd.to_datetime(
            trend_df[date_column], errors="coerce"
        )

        trend_df = trend_df.dropna(
            subset=[date_column, value_column]
        )

        trend_df = (
            trend_df.groupby(date_column)[value_column]
            .sum()
            .reset_index()
            .sort_values(date_column)
        )

        fig_line = px.line(
            trend_df,
            x=date_column,
            y=value_column,
            markers=True,
            title=f"{value_column} Trend",
            template="plotly_white"
        )
    elif numeric:
        fig_line = px.line(
            df[numeric].head(30),
            title="Numeric Data Trend",
            template="plotly_white"
        )
    else:
        fig_line = px.line(
            x=[0],
            y=[0],
            title="Trend Analysis",
            template="plotly_white"
        )

    charts = {
        "bar": json.dumps(
            fig_bar, cls=plotly.utils.PlotlyJSONEncoder
        ),
        "pie": json.dumps(
            fig_pie, cls=plotly.utils.PlotlyJSONEncoder
        ),
        "line": json.dumps(
            fig_line, cls=plotly.utils.PlotlyJSONEncoder
        )
    }

    # Automatic insights
    insights = []

    insights.append(
        f"Your dataset contains {stats['rows']} records "
        f"and {stats['columns']} columns."
    )

    insights.append(
        f"There are {stats['missing']} missing values "
        f"and {stats['duplicates']} duplicate records."
    )

    insights.append(
        f"The overall data quality score is "
        f"{stats['quality']}%."
    )

    if numeric:
        insights.append(
            f"The highest average value is in "
            f"{numeric[0]}: {df[numeric[0]].mean():.2f}."
        )

    if categorical:
        common = df[categorical[0]].mode(dropna=True)

        if not common.empty:
            insights.append(
                f"The most common {categorical[0]} is "
                f"{common.iloc[0]}."
            )

    preview = df.head(100).fillna("").to_html(
        classes="data-table",
        index=False,
        border=0
    )

    return render_template_string(
        HTML,
        filename=filename,
        stats=stats,
        total_value=round(total_value, 2),
        average_value=round(average_value, 2),
        primary_metric=primary_metric or "No numeric column",
        numeric=numeric,
        categorical=categorical,
        charts=charts,
        insights=insights,
        preview=preview
    )


@app.route("/")
def home():
    global last_data

    if last_data is not None:
        return make_dashboard(last_data, dataset_name)

    return make_dashboard(demo_data())


@app.route("/demo")
def demo():
    return make_dashboard(demo_data(), "Demo Dataset")


@app.route("/analyse", methods=["POST"])
def analyse():
    file = request.files.get("file")

    if not file or file.filename == "":
        return "Please select a dataset first.", 400

    filename = file.filename
    extension = os.path.splitext(filename)[1].lower()

    try:
        file_bytes = file.read()

        if extension == ".csv":
            df = pd.read_csv(io.BytesIO(file_bytes))

        elif extension in [".xlsx", ".xls"]:
            df = pd.read_excel(io.BytesIO(file_bytes))

        else:
            return "Only CSV, XLS and XLSX files are supported.", 400

        if df.empty:
            return "The uploaded dataset is empty.", 400

        return make_dashboard(df, filename)

    except Exception as error:
        return f"Unable to analyse dataset: {error}", 400


@app.route("/download")
def download():
    global last_data

    if last_data is None:
        return redirect(url_for("home"))

    output = io.BytesIO()

    last_data.to_csv(
        output,
        index=False,
        encoding="utf-8-sig"
    )

    output.seek(0)

    return send_file(
        output,
        mimetype="text/csv",
        as_attachment=True,
        download_name="insightboard_dataset.csv"
    )


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>INSIGHTBOARD AI | Data Analytics</title>

<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>

<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">

<style>

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: 'Inter', sans-serif;
    background: #f4f6fb;
    color: #20243a;
}

.sidebar {
    position: fixed;
    width: 245px;
    height: 100vh;
    background: #171a32;
    color: white;
    padding: 30px 20px;
}

.logo {
    font-size: 21px;
    font-weight: 800;
    color: #9b8cff;
    margin-bottom: 45px;
}

.nav-title {
    color: #9296b3;
    font-size: 11px;
    margin: 25px 0 12px;
    letter-spacing: 1.5px;
}

.nav-item {
    padding: 14px;
    border-radius: 10px;
    margin-bottom: 8px;
    color: #d4d5e2;
    font-size: 14px;
}

.nav-item.active {
    background: #35345b;
    color: white;
}

.main {
    margin-left: 245px;
    padding: 35px;
}

.topbar {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 30px;
    gap: 15px;
}

.topbar h1 {
    font-size: 26px;
    margin-bottom: 8px;
}

.subtitle {
    color: #85899d;
    font-size: 13px;
}

.profile {
    background: white;
    padding: 12px 18px;
    border-radius: 12px;
    font-weight: 600;
    font-size: 13px;
}

.upload-box {
    background: white;
    border-radius: 16px;
    padding: 25px;
    margin-bottom: 25px;
    box-shadow: 0 4px 20px #22222208;
}

.upload-box h3 {
    margin-bottom: 15px;
}

.upload-form {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
}

input[type=file] {
    padding: 12px;
    border: 1px dashed #aaa;
    border-radius: 8px;
    flex: 1;
    min-width: 200px;
}

button, .btn {
    border: none;
    padding: 12px 20px;
    border-radius: 9px;
    background: #7163e8;
    color: white;
    font-weight: 600;
    cursor: pointer;
    text-decoration: none;
    font-size: 13px;
}

button:hover, .btn:hover {
    background: #5949cf;
}

.demo-btn {
    background: #20243a;
}

.cards {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 18px;
    margin-bottom: 25px;
}

.card {
    background: white;
    padding: 23px;
    border-radius: 15px;
    box-shadow: 0 4px 20px #22222208;
}

.card p {
    color: #85899d;
    font-size: 12px;
    margin-bottom: 13px;
}

.card h2 {
    font-size: 26px;
    color: #292d47;
}

.card small {
    color: #777b90;
    font-size: 11px;
}

.section-title {
    font-size: 18px;
    margin: 28px 0 17px;
}

.charts {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 20px;
}

.chart-box {
    background: white;
    border-radius: 15px;
    padding: 15px;
    min-width: 0;
    box-shadow: 0 4px 20px #22222208;
}

.insights {
    background: white;
    padding: 24px;
    border-radius: 15px;
    margin-top: 25px;
}

.insight {
    padding: 13px;
    margin-top: 10px;
    background: #f5f4ff;
    border-left: 4px solid #7163e8;
    border-radius: 7px;
    font-size: 13px;
    line-height: 1.6;
}

.table-box {
    background: white;
    border-radius: 15px;
    padding: 20px;
    margin-top: 25px;
    overflow-x: auto;
}

.data-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 12px;
    margin-top: 15px;
    white-space: nowrap;
}

.data-table th {
    background: #f0efff;
    color: #4d47a1;
    padding: 13px;
    text-align: left;
}

.data-table td {
    padding: 12px;
    border-bottom: 1px solid #eee;
}

.data-table tr:hover {
    background: #f8f8ff;
}

.footer {
    text-align: center;
    padding: 35px;
    color: #888;
    font-size: 12px;
}

@media(max-width: 1000px) {
    .cards {
        grid-template-columns: repeat(2, 1fr);
    }

    .charts {
        grid-template-columns: 1fr;
    }
}

@media(max-width: 700px) {
    .sidebar {
        display: none;
    }

    .main {
        margin-left: 0;
        padding: 18px;
    }

    .cards {
        grid-template-columns: 1fr 1fr;
    }

    .topbar h1 {
        font-size: 20px;
    }
}

</style>
</head>

<body>

<aside class="sidebar">
    <div class="logo">✦ INSIGHTBOARD AI</div>

    <div class="nav-title">MAIN MENU</div>

    <div class="nav-item active">▦ Dashboard</div>
    <div class="nav-item">◈ Data Analysis</div>
    <div class="nav-item">▤ Reports</div>

    <div class="nav-title">TOOLS</div>

    <div class="nav-item">◉ Data Insights</div>
    <div class="nav-item">⚙ Settings</div>
</aside>

<main class="main">

    <header class="topbar">
        <div>
            <h1>Analytics Dashboard</h1>
            <p class="subtitle">
                Transform your raw data into meaningful insights.
            </p>
        </div>

        <div class="profile">✦ AI Analytics</div>
    </header>

    <section class="upload-box">
        <h3>Upload Your Dataset</h3>

        <form class="upload-form"
              action="/analyse"
              method="POST"
              enctype="multipart/form-data">

            <input type="file"
                   name="file"
                   accept=".csv,.xlsx,.xls"
                   required>

            <button type="submit">Analyse Dataset</button>

            <a href="/demo" class="btn demo-btn">
                Load Demo Data
            </a>

            <a href="/download" class="btn">
                Download CSV
            </a>

        </form>

        <p class="subtitle" style="margin-top:12px">
            Supported formats: CSV, XLSX and XLS
        </p>
    </section>

    <h3 class="section-title">Dataset Overview</h3>

    <div class="cards">

        <div class="card">
            <p>Total Records</p>
            <h2>{{ "{:,}".format(stats.rows) }}</h2>
            <small>Dataset entries</small>
        </div>

        <div class="card">
            <p>Total Columns</p>
            <h2>{{ stats.columns }}</h2>
            <small>Dataset attributes</small>
        </div>

        <div class="card">
            <p>Missing Values</p>
            <h2>{{ "{:,}".format(stats.missing) }}</h2>
            <small>Incomplete entries</small>
        </div>

        <div class="card">
            <p>Data Quality</p>
            <h2>{{ stats.quality }}%</h2>
            <small>{{ stats.duplicates }} duplicate records</small>
        </div>

    </div>

    <h3 class="section-title">Key Performance Metrics</h3>

    <div class="cards">

        <div class="card">
            <p>Primary Metric</p>
            <h2>{{ primary_metric }}</h2>
            <small>First numeric column</small>
        </div>

        <div class="card">
            <p>Total Value</p>
            <h2>{{ "{:,.2f}".format(total_value) }}</h2>
            <small>Sum of primary metric</small>
        </div>

        <div class="card">
            <p>Average Value</p>
            <h2>{{ "{:,.2f}".format(average_value) }}</h2>
            <small>Average of primary metric</small>
        </div>

        <div class="card">
            <p>Numeric Fields</p>
            <h2>{{ numeric|length }}</h2>
            <small>Numeric columns detected</small>
        </div>

    </div>

    <h3 class="section-title">Visual Analytics</h3>

    <div class="charts">

        <div class="chart-box">
            <div id="barChart"></div>
        </div>

        <div class="chart-box">
            <div id="pieChart"></div>
        </div>

        <div class="chart-box" style="grid-column:1 / -1">
            <div id="lineChart"></div>
        </div>

    </div>

    <section class="insights">

        <h3>✦ AI-Generated Data Insights</h3>

        {% for insight in insights %}
            <div class="insight">✧ {{ insight }}</div>
        {% endfor %}

    </section>

    <section class="table-box">

        <h3>Dataset Preview</h3>

        <p class="subtitle" style="margin-top:8px">
            Showing the first 100 records.
        </p>

        <div>
            {{ preview|safe }}
        </div>

    </section>

    <footer class="footer">
        INSIGHTBOARD AI © 2026 |
        Intelligent Data Analytics Dashboard
    </footer>

</main>

<script>

const barData = {{ charts.bar|safe }};
const pieData = {{ charts.pie|safe }};
const lineData = {{ charts.line|safe }};

const config = {
    responsive: true,
    displayModeBar: false
};

Plotly.newPlot(
    "barChart",
    barData.data,
    barData.layout,
    config
);

Plotly.newPlot(
    "pieChart",
    pieData.data,
    pieData.layout,
    config
);

Plotly.newPlot(
    "lineChart",
    lineData.data,
    lineData.layout,
    config
);

</script>

</body>
</html>
"""


if __name__ == "__main__":
    app.run(debug=True, port=5000)
