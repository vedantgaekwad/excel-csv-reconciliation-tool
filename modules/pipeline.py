"""
pipeline.py - Runs the 9-stage reconciliation pipeline and reports progress.
"""
import time
from datetime import datetime
from pathlib import Path

from modules import cleaner, comparator, report_generator, storage
from modules.config import REPORTS_DIR, MatchConfig, suggest_config
from modules.file_loader import get_file_info, load_file

STAGES = [
    "File Upload", "Data Validation", "Data Cleaning", "Data Matching", "Data Comparison",
    "Discrepancy Detection", "Analytics Generation", "Report Generation", "Database Storage",
]


class PipelineError(Exception):
    """Raised when a pipeline stage fails."""


def run_pipeline(df_a, df_b, name_a, name_b, config, progress_callback=None,
                 save_to_db=True, db_path=None, reports_dir=None, step_delay=0.0):
    """
    Run the full pipeline.
    progress_callback(stage_number, stage_name, percent, status, message)
        status is 'running', 'done' or 'failed'.
    Returns a dictionary with the results, statistics, report path and run id.
    """
    current = 1

    def notify(stage, status, message):
        if progress_callback:
            finished = stage if status == "done" else stage - 1
            progress_callback(stage, STAGES[stage - 1], int(finished / len(STAGES) * 100), status, message)
        if status == "done" and step_delay:
            time.sleep(step_delay)

    try:
        # 1. File upload ---------------------------------------------------
        current = 1
        notify(1, "running", "Receiving files...")
        info_a, info_b = get_file_info(df_a, name_a), get_file_info(df_b, name_b)
        total_records = len(df_a) + len(df_b)
        notify(1, "done", f"{name_a}: {len(df_a)} rows, {name_b}: {len(df_b)} rows "
                          f"(total records processed: {total_records})")

        # 2. Validation ----------------------------------------------------
        current = 2
        notify(2, "running", "Checking the matching rules and columns...")
        errors = config.validate()
        if errors:
            raise PipelineError(" ".join(errors))
        needed = list(config.key_columns) + list(config.compare_columns)
        for name, df in ((name_a, df_a), (name_b, df_b)):
            std_columns = cleaner.standardize_column_names(df.columns)
            missing = [c for c in needed if c not in std_columns]
            if missing:
                raise PipelineError(f"{name} does not contain the column(s): {', '.join(missing)}")
        notify(2, "done", "Files and matching rules are valid.")

        # 3. Cleaning ------------------------------------------------------
        current = 3
        notify(3, "running", "Cleaning and standardizing data...")
        clean_a, clean_b = cleaner.clean_dataframe(df_a), cleaner.clean_dataframe(df_b)
        changes = cleaner.count_cleaning_changes(df_a, clean_a) + cleaner.count_cleaning_changes(df_b, clean_b)
        exact_dups = len(cleaner.find_duplicate_rows(clean_a)) + len(cleaner.find_duplicate_rows(clean_b))
        notify(3, "done", f"{changes} cells standardized, {exact_dups} fully duplicated rows found.")

        # 4. Matching ------------------------------------------------------
        current = 4
        notify(4, "running", "Matching records by key columns...")
        comparator.check_columns(clean_a, clean_b, config)
        prep_a, prep_b = comparator.prepare_dataset(clean_a, config), comparator.prepare_dataset(clean_b, config)
        matching = comparator.match_keys(prep_a, prep_b)
        notify(4, "done", f"{len(matching['common_keys'])} keys exist in both files.")

        # 5. Comparison ----------------------------------------------------
        current = 5
        notify(5, "running", "Comparing values of matched records...")
        results = comparator.compare_matched_records(matching, config)
        notify(5, "done", f"{len(results['matched'])} records match completely, "
                          f"{len(results['mismatches'])} value mismatches found.")

        # 6. Discrepancy detection ----------------------------------------
        current = 6
        notify(6, "running", "Detecting missing records, duplicates and empty values...")
        results.update(comparator.detect_discrepancies(prep_a, prep_b, matching, config))
        notify(6, "done", f"{len(results['only_a'])} only in A, {len(results['only_b'])} only in B, "
                          f"{len(results['fuzzy'])} fuzzy suggestions.")

        # 7. Analytics -----------------------------------------------------
        current = 7
        notify(7, "running", "Calculating statistics...")
        results["stats"] = comparator.build_stats(results, len(df_a), len(df_b))
        notify(7, "done", f"{results['stats']['total_discrepancies']} discrepancies in total.")

        # 8. Report --------------------------------------------------------
        current = 8
        notify(8, "running", "Creating Excel report...")
        folder = Path(reports_dir or REPORTS_DIR)
        report_path = folder / f"reconciliation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        report_generator.generate_report(results, info_a, info_b, config, report_path)
        notify(8, "done", f"Report saved: {report_path.name}")

        # 9. Database ------------------------------------------------------
        current = 9
        notify(9, "running", "Saving run to the database...")
        run_id = None
        if save_to_db:
            run_id = storage.save_run(name_a, name_b, config, results, report_path, db_path)
        notify(9, "done", f"Saved as run #{run_id}." if run_id else "Database saving skipped.")

    except Exception as error:
        notify(current, "failed", str(error))
        if isinstance(error, PipelineError):
            raise
        raise PipelineError(str(error)) from error

    return {"results": results, "stats": results["stats"], "config": config, "report_path": str(report_path),
            "run_id": run_id, "file_a": name_a, "file_b": name_b, "info_a": info_a, "info_b": info_b,
            "total_records": total_records}


def run_from_files(path_a, path_b, config=None, progress_callback=None, **kwargs):
    """Load two files from disk and run the pipeline (used by the folder watcher)."""
    df_a, df_b = load_file(path_a), load_file(path_b)
    std_a = cleaner.standardize_column_names(df_a.columns)
    std_b = cleaner.standardize_column_names(df_b.columns)

    usable = (config is not None and not config.validate()
              and all(c in std_a and c in std_b for c in config.key_columns + config.compare_columns))
    if not usable:
        config = suggest_config(std_a, std_b)
    return run_pipeline(df_a, df_b, Path(path_a).name, Path(path_b).name, config,
                        progress_callback=progress_callback, **kwargs)
