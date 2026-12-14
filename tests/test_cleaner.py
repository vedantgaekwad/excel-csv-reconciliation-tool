import pandas as pd
from modules import cleaner


def test_standardize_column_names():
    names = cleaner.standardize_column_names([" Employee ID ", "Join Date", "Join Date"])
    assert names == ["employee_id", "join_date", "join_date_2"]


def test_clean_text_value_removes_extra_spaces():
    assert cleaner.clean_text_value("  hello    world ") == "hello world"


def test_missing_values_become_empty():
    for value in ["N/A", "null", "NaN", "  ", None]:
        assert cleaner.clean_text_value(value) == ""


def test_clean_dataframe_standardizes_dates_and_columns():
    df = pd.DataFrame({"Join Date": ["05/19/2017", "2017-05-19 00:00:00"], "Name ": [" Ann ", "N/A"]})
    cleaned = cleaner.clean_dataframe(df)
    assert list(cleaned.columns) == ["join_date", "name"]
    assert list(cleaned["join_date"]) == ["2017-05-19", "2017-05-19"]
    assert list(cleaned["name"]) == ["Ann", ""]


def test_find_duplicate_rows_by_key():
    df = pd.DataFrame({"id": ["1", "2", "2", "3"], "v": ["a", "b", "c", "d"]})
    assert len(cleaner.find_duplicate_rows(df, ["id"])) == 2


def test_count_missing_values():
    df = pd.DataFrame({"a": ["x", ""], "b": ["y", "z"]})
    assert cleaner.count_missing_values(df) == {"a": 1}


def test_count_cleaning_changes():
    raw = pd.DataFrame({"a": [" x ", "y"]})
    assert cleaner.count_cleaning_changes(raw, cleaner.clean_dataframe(raw)) == 1
