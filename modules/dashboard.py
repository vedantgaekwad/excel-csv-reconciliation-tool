"""
dashboard.py - KPI cards, Plotly charts and interactive tables (Streamlit).
"""
import pandas as pd
import plotly.express as px
import streamlit as st

TEAL = "#0F9D9A"
DARK_BLUE = "#0B2545"
MID_BLUE = "#13548A"
LIGHT_TEAL = "#7FD6D3"
ORANGE = "#E07A5F"
GOLD = "#F2B134"
PALETTE = [DARK_BLUE, TEAL, MID_BLUE, LIGHT_TEAL, ORANGE, GOLD, "#6C757D"]

CSS = f"""
<style>
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, {DARK_BLUE} 0%, #0d3b66 100%); }}
[data-testid="stSidebar"] * {{ color: #ffffff; }}
.hero {{ background: linear-gradient(120deg, {DARK_BLUE}, {TEAL}); color: white; padding: 2rem 2.2rem;
        border-radius: 14px; margin-bottom: 1.2rem; }}
.hero h1 {{ color: white; margin: 0 0 .4rem 0; font-size: 2rem; }}
.hero p {{ margin: 0; opacity: .92; font-size: 1.05rem; }}
.kpi-card {{ background: #ffffff; border-radius: 10px; padding: .9rem 1rem; margin-bottom: .6rem;
            box-shadow: 0 2px 8px rgba(11,37,69,.12); }}
.kpi-label {{ color: #5b6b7c; font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; }}
.kpi-value {{ color: {DARK_BLUE}; font-size: 1.9rem; font-weight: 700; }}
.step-card {{ background: #f1f8f8; border-left: 5px solid {TEAL}; border-radius: 8px;
             padding: .8rem 1rem; margin-bottom: .6rem; color: {DARK_BLUE}; }}
h1, h2, h3 {{ color: {DARK_BLUE}; }}
.stButton > button, .stDownloadButton > button {{ background: {TEAL}; color: white; border: none;
        border-radius: 8px; padding: .5rem 1.2rem; font-weight: 600; }}
.stButton > button:hover, .stDownloadButton > button:hover {{ background: {DARK_BLUE}; color: white; }}
</style>
"""


def apply_theme():
    """Inject the teal / dark blue CSS into the page."""
    st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ KPI cards
def kpi_card(label, value, accent=TEAL):
    return (f'<div class="kpi-card" style="border-left:6px solid {accent};">'
            f'<div class="kpi-label">{label}</div><div class="kpi-value">{value:,}</div></div>')


def show_kpis(stats):
    """Six KPI cards."""
    cards = [
        ("Total Records in File A", stats["total_a"], DARK_BLUE),
        ("Total Records in File B", stats["total_b"], MID_BLUE),
        ("Matched Records", stats["matched_records"], TEAL),
        ("Total Discrepancies", stats["total_discrepancies"], ORANGE),
        ("Missing Records", stats["missing_records"], GOLD),
        ("Duplicate Records", stats["duplicate_records"], "#6C757D"),
    ]
    columns = st.columns(len(cards))
    for column, (label, value, color) in zip(columns, cards):
        column.markdown(kpi_card(label, value, color), unsafe_allow_html=True)


# ------------------------------------------------------------------ charts
def category_counts(stats):
    """Discrepancy counts per category."""
    return {
        "Value Mismatches": stats["value_mismatches"],
        "Only in File A": stats["only_a"],
        "Only in File B": stats["only_b"],
        "Duplicates in A": stats["duplicate_rows_a"],
        "Duplicates in B": stats["duplicate_rows_b"],
        "Missing Values": stats["missing_values"],
        "Format Differences": stats["format_differences"],
        "Fuzzy Matches": stats["fuzzy_suggestions"],
    }


def _style(fig, title):
    fig.update_layout(title=title, margin=dict(l=10, r=10, t=50, b=10), height=360,
                      font=dict(color=DARK_BLUE), legend_title_text="")
    return fig


def pie_matched_vs_discrepancies(stats):
    problems = stats["mismatched_records"] + stats["only_a"] + stats["only_b"]
    data = pd.DataFrame({"Type": ["Matched Records", "Records with Discrepancies"],
                         "Count": [stats["matched_records"], problems]})
    fig = px.pie(data, names="Type", values="Count", color="Type",
                 color_discrete_map={"Matched Records": TEAL, "Records with Discrepancies": ORANGE})
    return _style(fig, "Matched Records vs Discrepancies")


def bar_discrepancy_categories(stats):
    counts = category_counts(stats)
    data = pd.DataFrame({"Category": list(counts), "Count": list(counts.values())})
    fig = px.bar(data, x="Category", y="Count", color="Category", text="Count", color_discrete_sequence=PALETTE)
    fig.update_layout(showlegend=False)
    return _style(fig, "Discrepancies by Category")


def donut_discrepancy_distribution(stats):
    counts = {k: v for k, v in category_counts(stats).items() if v > 0}
    data = pd.DataFrame({"Category": list(counts), "Count": list(counts.values())})
    fig = px.pie(data, names="Category", values="Count", hole=0.5, color_discrete_sequence=PALETTE)
    return _style(fig, "Distribution of Discrepancies")


def bar_record_counts(stats):
    data = pd.DataFrame({"File": ["File A", "File B"], "Records": [stats["total_a"], stats["total_b"]]})
    fig = px.bar(data, x="File", y="Records", color="File", text="Records",
                 color_discrete_sequence=[DARK_BLUE, TEAL])
    fig.update_layout(showlegend=False)
    return _style(fig, "File A vs File B Record Counts")


def column_duplicates(stats):
    data = pd.DataFrame({"File": ["File A", "File B"],
                         "Duplicate Records": [stats["duplicate_rows_a"], stats["duplicate_rows_b"]]})
    fig = px.bar(data, x="File", y="Duplicate Records", color="File", text="Duplicate Records",
                 color_discrete_sequence=[MID_BLUE, ORANGE])
    fig.update_layout(showlegend=False)
    return _style(fig, "Duplicate Records")


def comparison_matching_vs_non_matching(stats):
    data = pd.DataFrame({
        "File": ["File A", "File A", "File B", "File B"],
        "Result": ["Matching", "Non-Matching"] * 2,
        "Records": [stats["matched_records"], stats["mismatched_records"] + stats["only_a"],
                    stats["matched_records"], stats["mismatched_records"] + stats["only_b"]],
    })
    fig = px.bar(data, x="File", y="Records", color="Result", barmode="group", text="Records",
                 color_discrete_map={"Matching": TEAL, "Non-Matching": ORANGE})
    return _style(fig, "Matching vs Non-Matching Records")


# ------------------------------------------------------------------ tables
def filter_dataframe(df, text="", column=None):
    """Keep rows that contain `text` (in one column or in any column)."""
    if not text:
        return df
    if column and column in df.columns:
        mask = df[column].astype(str).str.contains(text, case=False, regex=False)
    else:
        mask = df.astype(str).apply(lambda col: col.str.contains(text, case=False, regex=False)).any(axis=1)
    return df[mask]


def show_table(df, key):
    """A table with a search box and a column filter."""
    if df.empty:
        st.info("No records in this category.")
        return
    left, right = st.columns([2, 1])
    text = left.text_input("Search", key=f"{key}_search", placeholder="Type to filter rows...")
    choice = right.selectbox("Search in", ["All columns"] + list(df.columns), key=f"{key}_col")
    filtered = filter_dataframe(df, text, None if choice == "All columns" else choice)
    st.caption(f"Showing {len(filtered)} of {len(df)} rows")
    st.dataframe(filtered, hide_index=True)


TABLES = [
    ("Value Mismatches", "mismatches"), ("Only in File A", "only_a"), ("Only in File B", "only_b"),
    ("Duplicates in A", "dup_a"), ("Duplicates in B", "dup_b"), ("Missing Values", "missing_values"),
    ("Format Differences", "format_diffs"), ("Fuzzy Suggestions", "fuzzy"), ("Matched Records", "matched"),
]


def show_detail_tables(results):
    """One tab per result table."""
    tabs = st.tabs([f"{label} ({len(results[key])})" for label, key in TABLES])
    for tab, (label, key) in zip(tabs, TABLES):
        with tab:
            show_table(results[key], key=f"detail_{key}")


# ------------------------------------------------------------------ full dashboard
def show_dashboard(results):
    """KPI cards + the six charts + a filterable discrepancy table."""
    stats = results["stats"]
    show_kpis(stats)
    st.markdown("### Charts")
    row1 = st.columns(2)
    row1[0].plotly_chart(pie_matched_vs_discrepancies(stats), key="chart_pie")
    row1[1].plotly_chart(bar_discrepancy_categories(stats), key="chart_bar")
    row2 = st.columns(2)
    if sum(category_counts(stats).values()) > 0:
        row2[0].plotly_chart(donut_discrepancy_distribution(stats), key="chart_donut")
    else:
        row2[0].success("No discrepancies found - nothing to show in the donut chart.")
    row2[1].plotly_chart(bar_record_counts(stats), key="chart_counts")
    row3 = st.columns(2)
    row3[0].plotly_chart(column_duplicates(stats), key="chart_dups")
    row3[1].plotly_chart(comparison_matching_vs_non_matching(stats), key="chart_compare")

    st.markdown("### Detailed discrepancy table")
    selected = st.selectbox("Choose a table", list(dict(TABLES)), key="dash_table_choice")
    key = dict(TABLES)[selected]
    show_table(results[key], key=f"dash_{key}")


def show_history(history):
    """History table and a small chart."""
    if history.empty:
        st.info("No reconciliation runs saved yet. Run a reconciliation first.")
        return
    nice = history.rename(columns={
        "id": "Run #", "run_date": "Date", "file_a": "File A", "file_b": "File B", "key_columns": "Keys",
        "records_a": "Records A", "records_b": "Records B", "matched": "Matched",
        "discrepancies": "Discrepancies", "missing_records": "Missing Records",
        "duplicate_records": "Duplicates", "match_rate": "Match Rate %"}).drop(columns=["report_path"])
    st.dataframe(nice, hide_index=True)
    chart_data = nice.sort_values("Run #").copy()
    chart_data["Run #"] = chart_data["Run #"].astype(str)
    fig = px.bar(chart_data, x="Run #", y=["Matched", "Discrepancies"], barmode="group",
                 color_discrete_sequence=[TEAL, ORANGE])
    st.plotly_chart(_style(fig, "Matched vs Discrepancies per Run"), key="chart_history")