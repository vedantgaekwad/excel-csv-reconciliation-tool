import pandas as pd
import pytest
from modules.file_loader import FileLoadError, get_file_info, load_file, validate_extension


def test_validate_extension():
    assert validate_extension("data.CSV") == ".csv"
    with pytest.raises(FileLoadError):
        validate_extension("notes.txt")


def test_load_csv(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id,name\n001,Ann\n002,Bob\n")
    df = load_file(path)
    assert list(df["id"]) == ["001", "002"]  # leading zeros are kept


def test_load_xlsx(tmp_path):
    path = tmp_path / "a.xlsx"
    pd.DataFrame({"id": [1, 2], "name": ["Ann", "Bob"]}).to_excel(path, index=False)
    df = load_file(path)
    assert len(df) == 2 and list(df.columns) == ["id", "name"]


def test_corrupted_excel_file(tmp_path):
    path = tmp_path / "bad.xlsx"
    path.write_bytes(b"this is not an excel file")
    with pytest.raises(FileLoadError):
        load_file(path)


def test_empty_csv(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("")
    with pytest.raises(FileLoadError):
        load_file(path)


def test_missing_file(tmp_path):
    with pytest.raises(FileLoadError):
        load_file(tmp_path / "missing.csv")


def test_file_info(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text("id,name\n1,\n2,Bob\n")
    info = get_file_info(load_file(path), path.name)
    assert info["Rows"] == 2 and info["Columns"] == 2 and info["Empty Cells"] == 1
