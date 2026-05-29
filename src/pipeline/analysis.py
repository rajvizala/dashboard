"""Part 2 -- Data Overview: Cell population frequency analysis.

Computes the relative frequency of each immune cell population within
every sample, producing a long-format summary table with columns:
    sample, total_count, population, count, percentage
"""

import os

import pandas as pd

from src.utils.db import get_connection


OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "output",
)


def compute_frequencies(db_path=None):
    """Query the database and compute per-sample cell population frequencies.

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        pandas.DataFrame with columns:
            sample, total_count, population, count, percentage
    """
    conn = get_connection(db_path)

    query = """
        SELECT
            cc.sample_id  AS sample,
            cc.population,
            cc.count
        FROM cell_counts cc
        ORDER BY cc.sample_id, cc.population
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    total_counts = df.groupby("sample")["count"].sum().reset_index()
    total_counts.columns = ["sample", "total_count"]

    result = df.merge(total_counts, on="sample")
    if (result["total_count"] <= 0).any():
        bad_samples = sorted(result.loc[result["total_count"] <= 0, "sample"].unique())
        raise ValueError(
            "Cannot compute percentages for samples with zero total cells: "
            + ", ".join(bad_samples[:10])
        )

    result["percentage"] = (result["count"] / result["total_count"]) * 100
    result["percentage"] = result["percentage"].round(2)

    result = result[["sample", "total_count", "population", "count", "percentage"]]
    result = result.sort_values(["sample", "population"]).reset_index(drop=True)

    return result


def save_summary_table(df, output_dir=None):
    """Write the frequency summary table to a CSV file.

    Args:
        df: DataFrame returned by compute_frequencies().
        output_dir: Directory for output files. Defaults to project output/.
    """
    if output_dir is None:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, "summary_table.csv")
    df.to_csv(output_path, index=False)
    print(f"Summary table saved to {output_path}")
    return output_path


def run(db_path=None):
    """Execute the full Part 2 analysis pipeline.

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        pandas.DataFrame with the frequency summary.
    """
    print("Part 2: Computing cell population frequencies ...")
    df = compute_frequencies(db_path)
    save_summary_table(df)
    print(f"  {len(df)} rows generated across {df['sample'].nunique()} samples.")
    return df
