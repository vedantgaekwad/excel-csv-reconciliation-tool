"""
config.py - Stores matching rules and application settings.
"""
from dataclasses import dataclass, field, asdict
from pathlib import Path

# ---------- Folder locations (relative to the project folder) ----------
BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "database" / "reconciliation.db"
INCOMING_DIR = BASE_DIR / "incoming"
REPORTS_DIR = BASE_DIR / "reports"
SAMPLE_DIR = BASE_DIR / "sample_data"

# ---------- General application settings ----------
APP_SETTINGS = {
    "app_title": "Excel & CSV Data Reconciliation Tool",
    "default_fuzzy_threshold": 85,      # 0-100, higher = stricter
    "default_numeric_tolerance": 0.0,   # allowed difference between numbers
    "preview_rows": 10,                 # rows shown in file previews
    "step_delay": 0.3,                  # seconds to pause between pipeline stages (so progress is visible)
}


def ensure_folders():
    """Create the working folders if they do not exist yet."""
    for folder in (DATABASE_PATH.parent, INCOMING_DIR, REPORTS_DIR, SAMPLE_DIR):
        folder.mkdir(parents=True, exist_ok=True)


@dataclass
class MatchConfig:
    """Holds all the matching rules chosen by the user."""
    key_columns: list = field(default_factory=list)      # columns that identify a record
    compare_columns: list = field(default_factory=list)  # columns whose values are compared
    case_sensitive: bool = False                         # "John" == "john" ?
    numeric_tolerance: float = 0.0                       # 100 vs 100.4 is OK if tolerance >= 0.4
    use_fuzzy: bool = False                              # use RapidFuzz suggestions
    fuzzy_threshold: int = 85                            # minimum similarity (%) for a suggestion

    def validate(self):
        """Return a list of error messages (empty list = configuration is fine)."""
        errors = []
        if not self.key_columns:
            errors.append("Select at least one matching key column.")
        if not [c for c in self.compare_columns if c not in self.key_columns]:
            errors.append("Select at least one column to compare (other than the key columns).")
        if self.numeric_tolerance < 0:
            errors.append("Numeric tolerance cannot be negative.")
        if not 0 <= self.fuzzy_threshold <= 100:
            errors.append("Fuzzy threshold must be between 0 and 100.")
        return errors

    def to_dict(self):
        return asdict(self)


def suggest_config(columns_a, columns_b):
    """Build a simple default configuration: first common column = key, the rest = compared."""
    common = [c for c in columns_a if c in columns_b]
    if not common:
        return MatchConfig()
    return MatchConfig(
        key_columns=[common[0]],
        compare_columns=common[1:],
        numeric_tolerance=APP_SETTINGS["default_numeric_tolerance"],
        fuzzy_threshold=APP_SETTINGS["default_fuzzy_threshold"],
    )
