from openpyxl import load_workbook
from modules.comparator import reconcile
from modules.config import MatchConfig
from modules.report_generator import generate_report
from tests.test_comparator import make_data

EXPECTED_SHEETS = ["Summary", "Matched Records", "Value Mismatches", "Records Only in File A",
                   "Records Only in File B", "Duplicate Records in File A", "Duplicate Records in File B",
                   "Missing Values", "Fuzzy Matching Suggestions"]


def build_report(tmp_path):
    df_a, df_b = make_data()
    config = MatchConfig(key_columns=["id"], compare_columns=["name", "amount"])
    results = reconcile(df_a, df_b, config)
    info = {"File Name": "x.csv", "Rows": 5}
    path = generate_report(results, info, info, config, tmp_path / "report.xlsx")
    return load_workbook(path), results


def test_report_has_all_sheets(tmp_path):
    workbook, _ = build_report(tmp_path)
    assert workbook.sheetnames == EXPECTED_SHEETS


def test_summary_contains_statistics(tmp_path):
    workbook, _ = build_report(tmp_path)
    values = [str(cell.value) for row in workbook["Summary"].iter_rows() for cell in row]
    assert "Matched records" in values and "Total discrepancies" in values


def test_empty_sheet_has_message(tmp_path):
    workbook, results = build_report(tmp_path)
    assert len(results["fuzzy"]) == 0
    assert workbook["Fuzzy Matching Suggestions"]["A2"].value == "No records found"
