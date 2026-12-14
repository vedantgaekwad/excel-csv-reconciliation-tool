"""
cleaner.py - Cleans and standardizes data before comparison.
"""
import re
import warnings
import pandas as pd

# Text values that really mean "no value"
MISSING_VALUES = {"", "nan", "none", "null", "n/a", "na", "#n/a", "-"}


def standardize_column_names(columns):
    """' Employee ID ' -> 'employee_id'. Duplicate names get _2, _3 ..."""
    new_names = []
    for name in columns:
        text = re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_") or "column"
        base, count = text, 2
        while text in new_names:
            text = f"{base}_{count}"
            count += 1
        new_names.append(text)
    return new_names


def clean_text_value(value):
    """Remove extra spaces and turn 'N/A', 'null' ... into an empty string."""
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ")      # non-breaking space
    text = re.sub(r"\s+", " ", text).strip()      # many spaces -> one space
    if text.lower() in MISSING_VALUES:
        return ""
    return text


def _to_iso_date(value):
    """Convert any readable date to YYYY-MM-DD. Leave other text unchanged."""
    if value == "":
        return ""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return pd.to_datetime(value).strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        return value


def clean_dataframe(df):
    """
    Return a cleaned copy of the data:
      - standard column names
      - trimmed text, missing values -> ""
      - columns with 'date' in the name -> YYYY-MM-DD
    """
    cleaned = df.copy()
    cleaned.columns = standardize_column_names(cleaned.columns)
    cleaned = cleaned.astype(object).fillna("")
    for column in cleaned.columns:
        cleaned[column] = cleaned[column].map(clean_text_value)
        if "date" in column:
            cleaned[column] = cleaned[column].map(_to_iso_date)
    return cleaned.reset_index(drop=True)


def count_cleaning_changes(raw_df, cleaned_df):
    """How many cells were changed by cleaning (used for the pipeline message)."""
    raw_values = raw_df.astype(object).fillna("").astype(str).values
    return int((raw_values != cleaned_df.values).sum())


def find_duplicate_rows(df, key_columns=None):
    """Return all rows that appear more than once (by key columns, or by the whole row)."""
    subset = key_columns if key_columns else None
    return df[df.duplicated(subset=subset, keep=False)]


def count_missing_values(df):
    """Return {column: number of empty cells} for columns that have empty cells."""
    counts = {col: int((df[col] == "").sum()) for col in df.columns}
    return {col: n for col, n in counts.items() if n > 0}
