"""
file_loader.py - Reads Excel (.xlsx, .xls) and CSV files into Pandas DataFrames.
"""
from pathlib import Path
import pandas as pd

ALLOWED_EXTENSIONS = [".csv", ".xlsx", ".xls"]


class FileLoadError(Exception):
    """Raised when a file cannot be read. The message is safe to show to the user."""


def validate_extension(filename):
    """Check the file extension and return it (lowercase). Raises FileLoadError if not allowed."""
    extension = Path(str(filename)).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise FileLoadError(
            f"'{filename}' is not supported. Please use one of: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    return extension


def _rewind(source):
    """Go back to the start of an uploaded file object (not needed for file paths)."""
    if hasattr(source, "seek"):
        source.seek(0)


def _read_csv(source):
    """Read a CSV. Try UTF-8 first, then Latin-1 for older files."""
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            _rewind(source)
            # dtype=str keeps values exactly as written (e.g. leading zeros are not lost)
            return pd.read_csv(source, dtype=str, keep_default_na=False, encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise FileLoadError("Could not decode the CSV file. Please save it as UTF-8.")


def load_file(source, filename=None):
    """
    Load a CSV/Excel file.
    source   : a file path or an uploaded file object (Streamlit upload)
    filename : used to detect the file type (taken from the source if not given)
    Returns a DataFrame where every value is text.
    """
    if filename is None:
        filename = getattr(source, "name", str(source))
    extension = validate_extension(filename)

    try:
        if extension == ".csv":
            df = _read_csv(source)
        else:
            _rewind(source)
            engine = "openpyxl" if extension == ".xlsx" else "xlrd"
            df = pd.read_excel(source, dtype=str, keep_default_na=False, engine=engine)
    except FileLoadError:
        raise
    except FileNotFoundError:
        raise FileLoadError(f"File not found: {filename}")
    except pd.errors.EmptyDataError:
        raise FileLoadError(f"'{filename}' is empty.")
    except Exception as error:  # corrupted file, wrong format, password protected ...
        raise FileLoadError(
            f"Could not read '{filename}'. The file may be corrupted or in the wrong format. ({error})"
        ) from error

    if len(df.columns) == 0:
        raise FileLoadError(f"'{filename}' has no columns.")
    if len(df) == 0:
        raise FileLoadError(f"'{filename}' has column headers but no data rows.")

    df.columns = [str(c).strip() for c in df.columns]
    return df


def get_file_info(df, filename):
    """Return a dictionary of basic information about a loaded file."""
    empty_cells = int((df.astype(str).apply(lambda col: col.str.strip() == "")).sum().sum())
    return {
        "File Name": Path(str(filename)).name,
        "Type": Path(str(filename)).suffix.upper().replace(".", ""),
        "Rows": int(len(df)),
        "Columns": int(df.shape[1]),
        "Column Names": ", ".join(str(c) for c in df.columns),
        "Empty Cells": empty_cells,
    }
