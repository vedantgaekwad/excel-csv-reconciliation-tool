"""
comparator.py - Compares File A and File B.

The work is split into small steps so the pipeline can show progress:
  prepare_dataset -> match_keys -> compare_matched_records -> detect_discrepancies -> build_stats
`reconcile()` runs all steps at once (handy for tests).
"""
import math
import pandas as pd
from rapidfuzz import fuzz, process

INTERNAL_COLUMNS = ["_row", "_key", "_key_blank"]
MISMATCH_COLUMNS = ["Key", "Column", "File A Value", "File B Value", "Similarity %", "Row in A", "Row in B"]
FORMAT_COLUMNS = ["Key", "Column", "File A Value", "File B Value", "Note"]
MISSING_COLUMNS = ["File", "Row", "Column", "Key"]
FUZZY_COLUMNS = ["Key in File A", "Closest Key in File B", "Similarity %", "Row in A", "Row in B"]


# ---------------------------------------------------------------- helpers
def to_number(text):
    """Turn '1,200.50' or '$10' into a float. Return None if the text is not a number."""
    cleaned = str(text).replace(",", "").replace("$", "").replace("%", "").strip()
    if cleaned == "":
        return None
    try:
        number = float(cleaned)
    except ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def normalize_key_value(value, case_sensitive):
    """Make key values comparable: '101.0' -> '101', ' ABC ' -> 'abc' (if not case sensitive)."""
    text = str(value).strip()
    number = to_number(text)
    if number is not None and number.is_integer():
        text = str(int(number))
    if not case_sensitive:
        text = text.lower()
    return text


def key_display(row, key_columns):
    """Readable key text for reports, e.g. 'EMP001' or 'EMP001 | Sales'."""
    return " | ".join(str(row[c]) for c in key_columns)


def compare_values(value_a, value_b, config):
    """
    Compare two cell values. Returns:
      'same'      - identical
      'format'    - same value but written differently (case, 50000 vs 50000.00, tolerance)
      'different' - real difference
    """
    if value_a == value_b:
        return "same"
    number_a, number_b = to_number(value_a), to_number(value_b)
    if number_a is not None and number_b is not None:
        if abs(number_a - number_b) <= config.numeric_tolerance:
            return "format"
        return "different"
    if not config.case_sensitive and value_a.lower() == value_b.lower():
        return "format"
    return "different"


def clean_output(df):
    """Remove helper columns and put the spreadsheet row number first."""
    output = df.copy()
    if "_row" in output.columns:
        output.insert(0, "row_number", output["_row"])
    return output.drop(columns=INTERNAL_COLUMNS, errors="ignore").reset_index(drop=True)


def check_columns(df_a, df_b, config):
    """Make sure the selected columns exist in both files."""
    needed = list(config.key_columns) + [c for c in config.compare_columns if c not in config.key_columns]
    for name, df in (("File A", df_a), ("File B", df_b)):
        missing = [c for c in needed if c not in df.columns]
        if missing:
            raise ValueError(f"{name} is missing these columns: {', '.join(missing)}")


# ---------------------------------------------------------------- step 1: prepare
def prepare_dataset(df, config):
    """Add helper columns: _row (spreadsheet row), _key (match key), _key_blank (key is empty)."""
    data = df.copy().reset_index(drop=True)
    data["_row"] = list(range(2, len(data) + 2))  # row 1 is the header
    keys, blanks = [], []
    for values in data[config.key_columns].itertuples(index=False, name=None):
        blanks.append(any(str(v).strip() == "" for v in values))
        keys.append(" | ".join(normalize_key_value(v, config.case_sensitive) for v in values))
    data["_key"] = keys
    data["_key_blank"] = blanks
    return data


# ---------------------------------------------------------------- step 2: match keys
def match_keys(prep_a, prep_b):
    """Find which keys exist in both files and which records are duplicated."""
    valid_a = prep_a[~prep_a["_key_blank"]]
    valid_b = prep_b[~prep_b["_key_blank"]]
    unique_a = valid_a.drop_duplicates(subset="_key", keep="first")
    unique_b = valid_b.drop_duplicates(subset="_key", keep="first")
    return {
        "unique_a": unique_a,
        "unique_b": unique_b,
        "dup_a": valid_a[valid_a["_key"].duplicated(keep=False)],
        "dup_b": valid_b[valid_b["_key"].duplicated(keep=False)],
        "common_keys": set(unique_a["_key"]) & set(unique_b["_key"]),
    }


# ---------------------------------------------------------------- step 3: compare values
def compare_matched_records(matching, config):
    """Compare the selected columns of every record that exists in both files."""
    compare_cols = [c for c in config.compare_columns if c not in config.key_columns]
    b_rows = {row["_key"]: row for row in matching["unique_b"].to_dict("records")}

    matched_rows, mismatch_rows, format_rows = [], [], []
    for row_a in matching["unique_a"].to_dict("records"):
        if row_a["_key"] not in b_rows:
            continue
        row_b = b_rows[row_a["_key"]]
        shown_key = key_display(row_a, config.key_columns)
        has_difference = False

        for column in compare_cols:
            value_a, value_b = row_a[column], row_b[column]
            status = compare_values(value_a, value_b, config)
            if status == "different":
                has_difference = True
                score = None  # stays empty when similarity is not calculated
                if config.use_fuzzy and value_a and value_b:
                    score = round(fuzz.ratio(value_a.lower(), value_b.lower()), 1)
                mismatch_rows.append({
                    "Key": shown_key, "Column": column, "File A Value": value_a, "File B Value": value_b,
                    "Similarity %": score, "Row in A": row_a["_row"], "Row in B": row_b["_row"],
                })
            elif status == "format":
                format_rows.append({
                    "Key": shown_key, "Column": column, "File A Value": value_a, "File B Value": value_b,
                    "Note": "Same value, different formatting",
                })
        if not has_difference:
            matched_rows.append(row_a)

    matched = clean_output(pd.DataFrame(matched_rows, columns=matching["unique_a"].columns))
    return {
        "matched": matched,
        "mismatches": pd.DataFrame(mismatch_rows, columns=MISMATCH_COLUMNS),
        "format_diffs": pd.DataFrame(format_rows, columns=FORMAT_COLUMNS),
    }


# ---------------------------------------------------------------- step 4: discrepancies
def find_missing_values(prep, file_label, config):
    """List empty cells in the key and compared columns."""
    columns = list(config.key_columns) + [c for c in config.compare_columns if c not in config.key_columns]
    rows = []
    for record in prep.to_dict("records"):
        for column in columns:
            if record[column] == "":
                rows.append({"File": file_label, "Row": record["_row"], "Column": column,
                             "Key": key_display(record, config.key_columns)})
    return pd.DataFrame(rows, columns=MISSING_COLUMNS)


def fuzzy_suggestions(only_a, only_b, config):
    """For records found only in A, suggest similar keys from the 'only in B' records (RapidFuzz)."""
    b_info = {r["_key"]: r for r in only_b.to_dict("records")}
    b_keys = list(b_info.keys())
    rows = []
    for row_a in only_a.to_dict("records"):
        best = process.extractOne(row_a["_key"], b_keys, scorer=fuzz.ratio,
                                  score_cutoff=config.fuzzy_threshold)
        if best is None:
            continue
        match_key, score, _ = best
        rows.append({
            "Key in File A": key_display(row_a, config.key_columns),
            "Closest Key in File B": key_display(b_info[match_key], config.key_columns),
            "Similarity %": round(score, 1),
            "Row in A": row_a["_row"], "Row in B": b_info[match_key]["_row"],
        })
    return pd.DataFrame(rows, columns=FUZZY_COLUMNS)


def detect_discrepancies(prep_a, prep_b, matching, config):
    """Find records missing from one file, duplicates, empty cells and fuzzy suggestions."""
    common = matching["common_keys"]
    only_a = matching["unique_a"][~matching["unique_a"]["_key"].isin(common)]
    only_b = matching["unique_b"][~matching["unique_b"]["_key"].isin(common)]

    missing = pd.concat([find_missing_values(prep_a, "File A", config),
                         find_missing_values(prep_b, "File B", config)], ignore_index=True)
    if config.use_fuzzy:
        fuzzy = fuzzy_suggestions(only_a, only_b, config)
    else:
        fuzzy = pd.DataFrame(columns=FUZZY_COLUMNS)

    return {
        "only_a": clean_output(only_a),
        "only_b": clean_output(only_b),
        "dup_a": clean_output(matching["dup_a"]),
        "dup_b": clean_output(matching["dup_b"]),
        "missing_values": missing,
        "fuzzy": fuzzy,
    }


# ---------------------------------------------------------------- step 5: statistics
def build_stats(results, total_a, total_b):
    """Count everything for the dashboard and the report."""
    matched = len(results["matched"])
    mismatched_records = results["mismatches"]["Key"].nunique()
    only_a, only_b = len(results["only_a"]), len(results["only_b"])
    dup_a, dup_b = len(results["dup_a"]), len(results["dup_b"])
    value_mismatches = len(results["mismatches"])
    missing_values = len(results["missing_values"])
    format_differences = len(results["format_diffs"])

    compared = matched + mismatched_records + only_a + only_b
    return {
        "total_a": total_a,
        "total_b": total_b,
        "matched_records": matched,
        "mismatched_records": mismatched_records,
        "only_a": only_a,
        "only_b": only_b,
        "missing_records": only_a + only_b,
        "duplicate_rows_a": dup_a,
        "duplicate_rows_b": dup_b,
        "duplicate_records": dup_a + dup_b,
        "value_mismatches": value_mismatches,
        "missing_values": missing_values,
        "format_differences": format_differences,
        "fuzzy_suggestions": len(results["fuzzy"]),
        # fuzzy suggestions are empty when fuzzy matching is switched off, so they only count when it is on
        "total_discrepancies": (value_mismatches + only_a + only_b + dup_a + dup_b + missing_values
                                + format_differences + len(results["fuzzy"])),
        "match_rate": round(matched / compared * 100, 1) if compared else 0.0,
    }


def reconcile(df_a, df_b, config):
    """Run every comparison step and return all results in one dictionary."""
    check_columns(df_a, df_b, config)
    prep_a = prepare_dataset(df_a, config)
    prep_b = prepare_dataset(df_b, config)
    matching = match_keys(prep_a, prep_b)
    results = compare_matched_records(matching, config)
    results.update(detect_discrepancies(prep_a, prep_b, matching, config))
    results["stats"] = build_stats(results, len(df_a), len(df_b))
    return results