import pandas as pd
from modules.comparator import compare_values, normalize_key_value, reconcile
from modules.config import MatchConfig


def make_data():
    df_a = pd.DataFrame({"id": ["1", "2", "3", "4", "4"], "name": ["Ann", "Bob", "Cara", "Dan", "Dan"],
                         "amount": ["10", "20", "30", "40", "40"]})
    df_b = pd.DataFrame({"id": ["1", "2", "3", "5"], "name": ["Ann", "Bobby", "cara", "Eve"],
                         "amount": ["10", "20", "30.0", "50"]})
    return df_a, df_b


def make_config(**changes):
    values = dict(key_columns=["id"], compare_columns=["name", "amount"], fuzzy_threshold=80, use_fuzzy=True)
    values.update(changes)
    return MatchConfig(**values)


def test_normalize_key_value():
    assert normalize_key_value(" ABC ", False) == "abc"
    assert normalize_key_value("101.0", True) == "101"


def test_compare_values_numeric_tolerance():
    assert compare_values("100", "100.4", make_config(numeric_tolerance=0.5)) == "format"
    assert compare_values("100", "100.4", make_config(numeric_tolerance=0.0)) == "different"


def test_compare_values_case():
    assert compare_values("Ann", "ann", make_config(case_sensitive=False)) == "format"
    assert compare_values("Ann", "ann", make_config(case_sensitive=True)) == "different"


def test_reconcile_counts():
    df_a, df_b = make_data()
    stats = reconcile(df_a, df_b, make_config())["stats"]
    assert stats["matched_records"] == 2        # ids 1 and 3 (3 differs only in formatting)
    assert stats["mismatched_records"] == 1     # id 2 (Bob vs Bobby)
    assert stats["only_a"] == 1                 # id 4
    assert stats["only_b"] == 1                 # id 5
    assert stats["duplicate_rows_a"] == 2       # id 4 twice
    assert stats["format_differences"] == 2     # "Cara/cara" and "30/30.0"


def test_mismatch_details():
    df_a, df_b = make_data()
    mismatches = reconcile(df_a, df_b, make_config())["mismatches"]
    assert list(mismatches["Column"]) == ["name"]
    assert mismatches.iloc[0]["File A Value"] == "Bob"
    assert mismatches.iloc[0]["File B Value"] == "Bobby"


def test_case_sensitive_creates_mismatch():
    df_a, df_b = make_data()
    stats = reconcile(df_a, df_b, make_config(case_sensitive=True))["stats"]
    assert stats["mismatched_records"] == 2


def test_missing_values_detected():
    df_a = pd.DataFrame({"id": ["1"], "name": [""]})
    df_b = pd.DataFrame({"id": ["1"], "name": ["Ann"]})
    results = reconcile(df_a, df_b, make_config(compare_columns=["name"]))
    assert len(results["missing_values"]) == 1
    assert results["stats"]["mismatched_records"] == 1


def test_fuzzy_suggestion():
    df_a = pd.DataFrame({"id": ["EMP-014"], "name": ["Paula"]})
    df_b = pd.DataFrame({"id": ["EMP014"], "name": ["Paula"]})
    config = make_config(compare_columns=["name"], fuzzy_threshold=80)
    assert len(reconcile(df_a, df_b, config)["fuzzy"]) == 1
    config.use_fuzzy = False
    assert len(reconcile(df_a, df_b, config)["fuzzy"]) == 0


def test_multiple_key_columns():
    df_a = pd.DataFrame({"a": ["1", "1"], "b": ["x", "y"], "v": ["10", "20"]})
    df_b = pd.DataFrame({"a": ["1", "1"], "b": ["x", "y"], "v": ["10", "99"]})
    config = make_config(key_columns=["a", "b"], compare_columns=["v"])
    stats = reconcile(df_a, df_b, config)["stats"]
    assert stats["matched_records"] == 1 and stats["mismatched_records"] == 1


def test_missing_column_raises_error():
    df_a, df_b = make_data()
    try:
        reconcile(df_a, df_b, make_config(compare_columns=["nope"]))
        assert False, "should raise"
    except ValueError:
        pass