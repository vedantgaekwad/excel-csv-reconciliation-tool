"""
report_generator.py - Creates the Excel reconciliation report with OpenPyXL.
"""
from datetime import datetime
from pathlib import Path
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# (worksheet name, key in the results dictionary) - in the required order
SHEETS = [
    ("Matched Records", "matched"),
    ("Value Mismatches", "mismatches"),
    ("Records Only in File A", "only_a"),
    ("Records Only in File B", "only_b"),
    ("Duplicate Records in File A", "dup_a"),
    ("Duplicate Records in File B", "dup_b"),
    ("Missing Values", "missing_values"),
    ("Fuzzy Matching Suggestions", "fuzzy"),
]


def build_summary(results, info_a, info_b, config):
    """Create the Summary sheet as a table of Section / Item / Value."""
    s = results["stats"]
    rows = [("Report", "Generated on", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))]
    for label, info in (("File A", info_a), ("File B", info_b)):
        for item, value in info.items():
            rows.append((label, item, value))
    rows += [
        ("Matching Rules", "Key columns", ", ".join(config.key_columns)),
        ("Matching Rules", "Compared columns", ", ".join(config.compare_columns)),
        ("Matching Rules", "Case sensitive", "Yes" if config.case_sensitive else "No"),
        ("Matching Rules", "Numeric tolerance", config.numeric_tolerance),
        ("Matching Rules", "Fuzzy matching", f"On ({config.fuzzy_threshold}%)" if config.use_fuzzy else "Off"),
        ("Statistics", "Total records in File A", s["total_a"]),
        ("Statistics", "Total records in File B", s["total_b"]),
        ("Statistics", "Matched records", s["matched_records"]),
        ("Statistics", "Records with value mismatches", s["mismatched_records"]),
        ("Statistics", "Records only in File A", s["only_a"]),
        ("Statistics", "Records only in File B", s["only_b"]),
        ("Statistics", "Duplicate rows in File A", s["duplicate_rows_a"]),
        ("Statistics", "Duplicate rows in File B", s["duplicate_rows_b"]),
        ("Statistics", "Value mismatches (cells)", s["value_mismatches"]),
        ("Statistics", "Missing values (cells)", s["missing_values"]),
        ("Statistics", "Formatting differences", s["format_differences"]),
        ("Statistics", "Fuzzy suggestions", s["fuzzy_suggestions"]),
        ("Statistics", "Total discrepancies", s["total_discrepancies"]),
        ("Statistics", "Record match rate (%)", s["match_rate"]),
    ]
    return pd.DataFrame(rows, columns=["Section", "Item", "Value"])


def style_sheet(sheet):
    """Dark blue header, auto column width and a frozen header row."""
    header_fill = PatternFill("solid", fgColor="0B2545")
    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for column_cells in sheet.columns:
        longest = max(len(str(c.value)) if c.value is not None else 0 for c in column_cells)
        sheet.column_dimensions[get_column_letter(column_cells[0].column)].width = min(max(longest + 3, 12), 60)
    sheet.freeze_panes = "A2"


def generate_report(results, info_a, info_b, config, output_path):
    """Write the Excel report and return its path."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        build_summary(results, info_a, info_b, config).to_excel(writer, sheet_name="Summary", index=False)
        for sheet_name, key in SHEETS:
            table = results[key]
            if table.empty:  # keep the sheet, but say that it is empty
                table = pd.DataFrame({"Message": ["No records found"]})
            table.to_excel(writer, sheet_name=sheet_name, index=False)
        for sheet in writer.book.worksheets:
            style_sheet(sheet)
    return str(output_path)
