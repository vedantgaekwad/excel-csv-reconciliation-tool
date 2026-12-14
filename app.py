"""
app.py - Main Streamlit application. Run with:  streamlit run app.py
Only the user interface lives here; the real work is done by the modules.
"""
from pathlib import Path

import streamlit as st

from modules import cleaner, dashboard, file_loader, pipeline, storage
from modules.config import (APP_SETTINGS, DATABASE_PATH, INCOMING_DIR, REPORTS_DIR, SAMPLE_DIR,
                            MatchConfig, ensure_folders, suggest_config)
from modules.watcher import IncomingWatcher

st.set_page_config(page_title="Reconciliation Tool", page_icon="📊", layout="wide")
dashboard.apply_theme()
ensure_folders()
storage.init_db()

PAGES = ["🏠 Home Dashboard", "📤 Upload Files", "⚙️ Matching Configuration", "✅ Reconciliation Results",
         "📈 Analytics Dashboard", "🕘 Reconciliation History", "🔧 Settings"]

# Default values stored between button clicks
for key, default in {"df_a": None, "df_b": None, "name_a": "", "name_b": "", "config": None, "run": None,
                     "step_delay": APP_SETTINGS["step_delay"], "preview_rows": APP_SETTINGS["preview_rows"]
                     }.items():
    st.session_state.setdefault(key, default)


@st.cache_resource
def get_watcher():
    """Create and start the folder watcher once (it keeps running in the background)."""
    watcher = IncomingWatcher(INCOMING_DIR)
    watcher.start()
    return watcher


watcher = get_watcher()


# ================================================================ helpers
def files_ready():
    return st.session_state["df_a"] is not None and st.session_state["df_b"] is not None


def store_uploaded(slot, uploaded):
    """Read an uploaded file and keep it in session state (only when it is a new file)."""
    file_id = f"{uploaded.name}-{uploaded.size}"
    if st.session_state.get(f"id_{slot}") == file_id:
        return
    try:
        st.session_state[f"df_{slot}"] = file_loader.load_file(uploaded, uploaded.name)
        st.session_state[f"name_{slot}"] = uploaded.name
        st.session_state[f"id_{slot}"] = file_id
    except file_loader.FileLoadError as error:
        st.error(f"File {slot.upper()}: {error}")


def show_preview(slot):
    df, name = st.session_state[f"df_{slot}"], st.session_state[f"name_{slot}"]
    if df is None:
        st.info(f"File {slot.upper()} not loaded yet.")
        return
    info = file_loader.get_file_info(df, name)
    st.markdown(f"**{info['File Name']}**  ·  {info['Type']}  ·  {info['Rows']} rows  ·  "
                f"{info['Columns']} columns  ·  {info['Empty Cells']} empty cells")
    st.caption("Columns: " + info["Column Names"])
    st.dataframe(df.head(st.session_state["preview_rows"]), hide_index=True)


STATUS_ICON = {"done": "✅", "running": "⏳", "failed": "❌"}


def run_with_live_progress(run_function):
    """
    Show the live pipeline (progress bar, stage list, messages) while `run_function` works.
    run_function receives the progress callback and must return the pipeline result.
    """
    bar = st.progress(0)
    status_box = st.empty()
    stage_box = st.empty()
    states = {}

    def callback(stage, name, percent, state, message):
        states[stage] = (state, message)
        bar.progress(percent)
        lines = []
        for number, stage_name in enumerate(pipeline.STAGES, start=1):
            icon, text = "⚪", ""
            if number in states:
                icon, text = STATUS_ICON[states[number][0]], states[number][1]
            lines.append(f"{icon} **{number}. {stage_name}** — {text}")
        stage_box.markdown("\n\n".join(lines))
        label = {"running": "Processing", "done": "Completed", "failed": "FAILED"}[state]
        status_box.info(f"Stage {stage}/{len(pipeline.STAGES)} · {name} · {label} · {percent}%")

    try:
        result = run_function(callback)
    except pipeline.PipelineError as error:
        status_box.error(f"Reconciliation failed: {error}")
        return None
    except file_loader.FileLoadError as error:
        status_box.error(f"Could not read a file: {error}")
        return None
    bar.progress(100)
    status_box.success(f"Reconciliation completed successfully! {result['total_records']} records processed "
                       f"(run #{result['run_id']}). Open 'Reconciliation Results' or 'Analytics Dashboard'.")
    st.session_state["run"] = result
    return result


def download_report_button(path, key):
    if path and Path(path).exists():
        with open(path, "rb") as file:
            st.download_button("⬇️ Download Excel Report", file.read(), file_name=Path(path).name,
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=key)


# ================================================================ pages
def page_home():
    st.markdown("""<div class="hero"><h1>Data Reconciliation Automation</h1>
        <p>Compare two Excel or CSV files, find every discrepancy, visualize it and download a report —
        no coding needed.</p></div>""", unsafe_allow_html=True)
    run = st.session_state["run"]
    if run:
        st.subheader("Latest reconciliation")
        st.caption(f"{run['file_a']}  vs  {run['file_b']}")
        dashboard.show_kpis(run["stats"])
    else:
        st.info("No reconciliation has been run in this session yet. Follow the steps below to start.")

    st.subheader("How it works")
    steps = ["**Upload** two CSV/Excel files (or load the sample data).",
             "**Configure** the key columns, columns to compare and tolerances.",
             "**Run** the live pipeline and watch every stage.",
             "**Review** discrepancies, charts and download the Excel report."]
    columns = st.columns(4)
    for number, (column, text) in enumerate(zip(columns, steps), start=1):
        column.markdown(f'<div class="step-card"><b>Step {number}</b><br>{text}</div>', unsafe_allow_html=True)

    st.subheader("Processing pipeline")
    st.markdown(" → ".join(pipeline.STAGES))


def page_upload():
    st.header("Upload Files")
    left, right = st.columns(2)
    with left:
        uploaded_a = st.file_uploader("File A", type=["csv", "xlsx", "xls"], key="up_a")
    with right:
        uploaded_b = st.file_uploader("File B", type=["csv", "xlsx", "xls"], key="up_b")
    if uploaded_a:
        store_uploaded("a", uploaded_a)
    if uploaded_b:
        store_uploaded("b", uploaded_b)

    if st.button("🧪Load sample data"):
        for slot in ("a", "b"):
            path = SAMPLE_DIR / f"file_{slot}.csv"
            st.session_state[f"df_{slot}"] = file_loader.load_file(path)
            st.session_state[f"name_{slot}"] = path.name
            st.session_state[f"id_{slot}"] = "sample"
        st.session_state["config"] = None

    st.subheader("Previews")
    left, right = st.columns(2)
    with left:
        st.markdown("#### File A")
        show_preview("a")
    with right:
        st.markdown("#### File B")
        show_preview("b")
    if files_ready():
        st.success("Both files are loaded. Continue to 'Matching Configuration'.")

    # ---- incoming folder monitor
    st.divider()
    st.subheader("Incoming folder monitor")
    st.caption(f"Drop two CSV/Excel files into: {INCOMING_DIR}")
    if watcher.is_running:
        st.success("Watcher is running.")
    else:
        st.warning("Watcher is stopped (start it in Settings).")
    st.button("🔄 Refresh list")
    ready = watcher.get_ready_files()
    if watcher.get_pending_files():
        st.info("Waiting for files that are still being copied: " + ", ".join(p.name for p in watcher.get_pending_files()))
    if ready:
        st.write("Ready files:", ", ".join(p.name for p in ready))
    else:
        st.write("No new files detected.")
    if st.button("▶️ Reconcile the two oldest incoming files"):
        pair = watcher.get_pair()
        if pair is None:
            st.warning("Two complete files are needed in the incoming folder.")
        else:
            result = run_with_live_progress(lambda cb: pipeline.run_from_files(
                pair[0], pair[1], st.session_state["config"], progress_callback=cb,
                step_delay=st.session_state["step_delay"]))
            if result:
                watcher.mark_processed(pair)


def page_config():
    st.header("Matching Configuration")
    if not files_ready():
        st.warning("Please upload both files first (or load the sample data).")
        return
    cols_a = cleaner.standardize_column_names(st.session_state["df_a"].columns)
    cols_b = cleaner.standardize_column_names(st.session_state["df_b"].columns)
    common = [c for c in cols_a if c in cols_b]
    if not common:
        st.error("The two files have no column names in common, so they cannot be compared.")
        return
    st.caption("Column names are standardized (lowercase, underscores). Only columns that exist in both files are listed.")

    saved = st.session_state["config"] or suggest_config(cols_a, cols_b)
    left, right = st.columns(2)
    with left:
        keys = st.multiselect("Matching key column(s)", common,
                              default=[c for c in saved.key_columns if c in common])
        options = [c for c in common if c not in keys]
        compare = st.multiselect("Columns to compare", options,
                                 default=[c for c in saved.compare_columns if c in options])
    with right:
        case_sensitive = st.checkbox("Case sensitive", value=saved.case_sensitive)
        tolerance = st.number_input("Numeric tolerance", min_value=0.0, value=float(saved.numeric_tolerance),
                                    step=0.1, help="Numbers that differ by this much or less count as equal.")
        use_fuzzy = st.checkbox("Use fuzzy matching (RapidFuzz)", value=saved.use_fuzzy)
        threshold = st.slider("Fuzzy threshold (%)", 50, 100, int(saved.fuzzy_threshold), disabled=not use_fuzzy)

    config = MatchConfig(keys, compare, case_sensitive, tolerance, use_fuzzy, threshold)
    st.session_state["config"] = config

    st.divider()
    if st.button("🚀 Run Reconciliation"):
        errors = config.validate()
        if errors:
            for error in errors:
                st.error(error)
        else:
            run_with_live_progress(lambda cb: pipeline.run_pipeline(
                st.session_state["df_a"], st.session_state["df_b"], st.session_state["name_a"],
                st.session_state["name_b"], config, progress_callback=cb,
                step_delay=st.session_state["step_delay"]))


def page_results():
    st.header("Reconciliation Results")
    run = st.session_state["run"]
    if not run:
        st.info("No results yet. Run a reconciliation first.")
        return
    st.caption(f"{run['file_a']}  vs  {run['file_b']}  ·  record match rate {run['stats']['match_rate']}%")
    dashboard.show_kpis(run["stats"])
    download_report_button(run["report_path"], "dl_results")
    st.markdown("### Detailed results")
    dashboard.show_detail_tables(run["results"])


def page_analytics():
    st.header("Analytics Dashboard")
    run = st.session_state["run"]
    if not run:
        st.info("No results yet. Run a reconciliation first.")
        return
    dashboard.show_dashboard(run["results"])
    download_report_button(run["report_path"], "dl_analytics")


def page_history():
    st.header("Reconciliation History")
    history = storage.get_history()
    dashboard.show_history(history)
    if history.empty:
        return
    st.markdown("### View a previous run")
    run_id = st.selectbox("Run #", list(history["id"]))
    row = history[history["id"] == run_id].iloc[0]
    st.caption(f"{row['file_a']} vs {row['file_b']} · {row['run_date']}")
    details = storage.get_run_details(run_id)
    dashboard.show_table(details, key="history_details")
    download_report_button(row["report_path"], f"dl_history_{run_id}")


def page_settings():
    st.header("Settings")
    st.subheader("Application")
    st.session_state["step_delay"] = st.slider("Pause between pipeline stages (seconds)", 0.0, 1.5,
                                               float(st.session_state["step_delay"]), 0.1)
    st.session_state["preview_rows"] = st.slider("Rows in file previews", 5, 50, int(st.session_state["preview_rows"]))

    st.subheader("Folders")
    st.code(f"Database : {DATABASE_PATH}\nIncoming : {INCOMING_DIR}\nReports  : {REPORTS_DIR}")

    st.subheader("Folder watcher")
    if watcher.is_running:
        st.success("Running")
        if st.button("Stop watcher"):
            watcher.stop()
            st.rerun()
    else:
        st.warning("Stopped")
        if st.button("Start watcher"):
            watcher.start()
            st.rerun()

    st.subheader("History")
    confirm = st.checkbox("I want to delete all saved reconciliation history")
    if st.button("Delete history") and confirm:
        storage.delete_all_history()
        st.success("History deleted.")


# ================================================================ sidebar + navigation
with st.sidebar:
    st.markdown("## 📊 Reconciliation Tool")
    st.caption("Excel & CSV data reconciliation")
    page = st.radio("Navigation", PAGES, label_visibility="collapsed")
    st.divider()
    st.caption(f"File A: {st.session_state['name_a'] or '—'}")
    st.caption(f"File B: {st.session_state['name_b'] or '—'}")
    st.caption("Watcher: " + ("running ✅" if watcher.is_running else "stopped ⛔"))

PAGE_FUNCTIONS = {"🏠 Home Dashboard": page_home, "📤 Upload Files": page_upload, "⚙️ Matching Configuration": page_config,
 "✅ Reconciliation Results": page_results, "📈 Analytics Dashboard": page_analytics,
 "🕘 Reconciliation History": page_history, "🔧 Settings": page_settings}
PAGE_FUNCTIONS[page]()
