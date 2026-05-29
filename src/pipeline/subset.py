"""Part 4 -- Data Subset Analysis: Baseline melanoma PBMC samples on miraclib.

Identifies baseline (time_from_treatment_start = 0) melanoma PBMC samples
treated with miraclib, then reports:
    - Sample counts per project
    - Responder vs non-responder counts
    - Male vs female counts
"""

import os

import pandas as pd

from src.utils.db import get_connection


OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "output",
)


def get_baseline_samples(db_path=None):
    """Query baseline melanoma PBMC samples treated with miraclib.

    Filters:
        - condition  = melanoma
        - sample_type = PBMC
        - time_from_treatment_start = 0
        - treatment  = miraclib

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        pandas.DataFrame with one row per qualifying sample, including
        subject demographics and project information.
    """
    conn = get_connection(db_path)

    query = """
        SELECT
            s.sample_id,
            s.project,
            s.subject_id,
            sub.condition,
            sub.sex,
            s.treatment,
            s.response,
            s.sample_type,
            s.time_from_treatment_start
        FROM samples s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        WHERE sub.condition = 'melanoma'
          AND s.sample_type = 'PBMC'
          AND s.time_from_treatment_start = 0
          AND s.treatment = 'miraclib'
        ORDER BY s.project, s.sample_id
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


def analyze_subset(df):
    """Compute summary breakdowns from the baseline sample set.

    Args:
        df: DataFrame from get_baseline_samples().

    Returns:
        Dict containing:
            samples_per_project: DataFrame
            response_counts: DataFrame
            gender_counts: DataFrame
    """
    samples_per_project = (
        df.groupby("project")["sample_id"]
        .count()
        .reset_index()
        .rename(columns={"sample_id": "sample_count"})
    )

    # Use distinct subjects for response and gender counts.
    subjects = df.drop_duplicates(subset=["subject_id"])

    response_counts = (
        subjects.groupby("response")["subject_id"]
        .count()
        .reset_index()
        .rename(columns={"subject_id": "subject_count", "response": "response_status"})
    )

    gender_counts = (
        subjects.groupby("sex")["subject_id"]
        .count()
        .reset_index()
        .rename(columns={"subject_id": "subject_count", "sex": "gender"})
    )

    return {
        "samples_per_project": samples_per_project,
        "response_counts": response_counts,
        "gender_counts": gender_counts,
    }


def save_subset_report(df, summary, output_dir=None):
    """Write subset analysis results to CSV files.

    Args:
        df: Raw baseline samples DataFrame.
        summary: Dict returned by analyze_subset().
        output_dir: Output directory. Defaults to project output/.
    """
    if output_dir is None:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    # Save the filtered sample list.
    samples_path = os.path.join(output_dir, "baseline_samples.csv")
    df.to_csv(samples_path, index=False)
    print(f"Baseline samples saved to {samples_path}")

    # Save summary breakdowns into a single report.
    report_path = os.path.join(output_dir, "subset_report.csv")
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write("--- Samples per Project ---\n")
        summary["samples_per_project"].to_csv(fh, index=False)
        fh.write("\n--- Responders vs Non-responders ---\n")
        summary["response_counts"].to_csv(fh, index=False)
        fh.write("\n--- Gender Breakdown ---\n")
        summary["gender_counts"].to_csv(fh, index=False)
    print(f"Subset report saved to {report_path}")


def run(db_path=None):
    """Execute the full Part 4 analysis pipeline.

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        Tuple of (baseline samples DataFrame, summary dict).
    """
    print("Part 4: Subset analysis -- baseline melanoma PBMC miraclib samples ...")
    df = get_baseline_samples(db_path)
    print(f"  Found {len(df)} qualifying samples.")

    summary = analyze_subset(df)

    print("  Samples per project:")
    for _, row in summary["samples_per_project"].iterrows():
        print(f"    {row['project']}: {row['sample_count']}")

    print("  Response breakdown (unique subjects):")
    for _, row in summary["response_counts"].iterrows():
        print(f"    {row['response_status']}: {row['subject_count']}")

    print("  Gender breakdown (unique subjects):")
    for _, row in summary["gender_counts"].iterrows():
        print(f"    {row['gender']}: {row['subject_count']}")

    save_subset_report(df, summary)
    return df, summary
