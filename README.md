# Excel & CSV Data Reconciliation Automation Tool
*with Live Pipeline, Analytics and Visualization*

A beginner-friendly Python web app that compares two Excel/CSV files, finds every difference,
shows interactive charts, saves history in SQLite and creates a downloadable Excel report.

**Technologies:** Python, Pandas, OpenPyXL, Streamlit, Plotly, RapidFuzz, SQLite, Watchdog, Pytest, VS Code.

## 1. Installation (step by step)
1. Install Python 3.10 or newer and open this folder in **VS Code**.
2. Open the VS Code terminal (`Terminal > New Terminal`).
3. (Recommended) create a virtual environment:
   - `python -m venv venv` then `venv\Scripts\activate`
4. Install the libraries: `pip install -r requirements.txt`

## 2. Run the application
```
streamlit run app.py
```
The browser opens at http://localhost:8501.

**Quick demo:** `Upload Files` -> **Load sample data** -> `Matching Configuration` -> **Run Reconciliation**
-> view `Reconciliation Results`, `Analytics Dashboard`, `Reconciliation History`.

## 3. Run the tests
```
python -m pytest -v
```

## 4. Folder watcher (automatic mode)
Copy two `.csv`/`.xlsx`/`.xls` files into `incoming/`. On the **Upload Files** page click
**Reconcile the two oldest incoming files**. Files still being copied are ignored until their size stops
changing. Processed files are moved to `incoming/processed/`. Without saved settings the first common column
is used as the key and all other common columns are compared.

## 5. Modules explained
| File | What it does |
|---|---|
| `app.py` | Streamlit interface: sidebar, 7 pages, live pipeline display. Contains no business logic. |
| `modules/file_loader.py` | Validates extensions, reads CSV/XLSX/XLS, handles corrupted/empty files, file info. |
| `modules/cleaner.py` | Trims spaces, handles missing values, standardizes column names and dates, finds duplicates. |
| `modules/config.py` | `MatchConfig` (keys, compared columns, case sensitivity, tolerance, fuzzy threshold) and app settings/paths. |
| `modules/comparator.py` | Matches records by key, finds value mismatches, missing records, duplicates, formatting differences, RapidFuzz suggestions. |
| `modules/report_generator.py` | Builds the 9-sheet Excel report with OpenPyXL styling. |
| `modules/storage.py` | SQLite tables `runs` and `run_details`; save/view/delete history. |
| `modules/pipeline.py` | Runs the 9 stages and reports progress to the UI through a callback. |
| `modules/watcher.py` | Watchdog observer for `incoming/`; waits until files are complete. |
| `modules/dashboard.py` | KPI cards, 6 Plotly charts, searchable tables, history view, theme CSS. |

## 6. Pipeline
File Upload -> Data Validation -> Data Cleaning -> Data Matching -> Data Comparison ->
Discrepancy Detection -> Analytics Generation -> Report Generation -> Database Storage

## 7. How comparison rules work
- **Key columns** identify a record (several keys are allowed). Keys like `101` and `101.0` are treated as equal.
- **Same value, different format** (e.g. `Ann`/`ann` when case-insensitive, `50000`/`50000.00`, numbers within the tolerance)
  counts as a *formatting difference*, not a mismatch.
- **Fuzzy matching** suggests that a record only in File A may be the same as a similar key only in File B
  (e.g. `EMP-014` vs `EMP014`), and shows a similarity % for mismatching text values.
- **Duplicates** are records whose key appears more than once in the same file; the first one is used for comparison.

## 8. Troubleshooting
- `ModuleNotFoundError`: run commands from the project folder and install `requirements.txt`.
- `.xls` files need the `xlrd` package (already in requirements).
- Port busy: `streamlit run app.py --server.port 8502`.
