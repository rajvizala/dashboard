"""Part 3 -- Statistical Analysis: Responders vs non-responders.

Compares cell population relative frequencies between responding and
non-responding melanoma patients treated with miraclib (PBMC samples only).
Generates boxplots and performs Mann-Whitney U tests for each population.
"""

import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from scipy import stats

from src.utils.db import get_connection


OUTPUT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "output",
)

POPULATIONS = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]


def get_melanoma_miraclib_data(db_path=None):
    """Retrieve frequency data for melanoma PBMC patients on miraclib.

    Filters the database for:
        - condition = melanoma
        - treatment = miraclib
        - sample_type = PBMC
        - response in ('yes', 'no')

    Computes relative frequencies inline via SQL window functions.

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        pandas.DataFrame with columns:
            sample, response, population, count, total_count, percentage
    """
    conn = get_connection(db_path)

    query = """
        SELECT
            s.sample_id   AS sample,
            s.response,
            cc.population,
            cc.count,
            sample_totals.total_count,
            ROUND(CAST(cc.count AS REAL) / sample_totals.total_count * 100, 2)
                AS percentage
        FROM samples s
        JOIN subjects sub ON s.subject_id = sub.subject_id
        JOIN cell_counts cc ON s.sample_id = cc.sample_id
        JOIN (
            SELECT sample_id, SUM(count) AS total_count
            FROM cell_counts
            GROUP BY sample_id
        ) sample_totals ON s.sample_id = sample_totals.sample_id
        WHERE sub.condition = 'melanoma'
          AND s.treatment   = 'miraclib'
          AND s.sample_type = 'PBMC'
          AND s.response IN ('yes', 'no')
        ORDER BY s.sample_id, cc.population
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df


def create_boxplot(df, output_dir=None):
    """Generate a grouped boxplot of population frequencies by response.

    Args:
        df: DataFrame from get_melanoma_miraclib_data().
        output_dir: Output directory. Defaults to project output/.

    Returns:
        Path to the saved PNG file.
    """
    if output_dir is None:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    population_labels = {
        "b_cell": "B Cell",
        "cd4_t_cell": "CD4 T Cell",
        "cd8_t_cell": "CD8 T Cell",
        "monocyte": "Monocyte",
        "nk_cell": "NK Cell",
    }

    plot_df = df.copy()
    plot_df["population_label"] = plot_df["population"].map(population_labels)
    plot_df["response_label"] = plot_df["response"].map(
        {"yes": "Responder", "no": "Non-responder"}
    )

    sns.set_theme(style="whitegrid", font_scale=1.1)
    fig, ax = plt.subplots(figsize=(14, 7))

    palette = {"Responder": "#2196F3", "Non-responder": "#FF5722"}

    sns.boxplot(
        data=plot_df,
        x="population_label",
        y="percentage",
        hue="response_label",
        palette=palette,
        width=0.6,
        fliersize=3,
        ax=ax,
    )

    ax.set_title(
        "Cell Population Frequencies: Responders vs Non-responders\n"
        "(Melanoma, Miraclib, PBMC)",
        fontsize=14,
        fontweight="bold",
        pad=15,
    )
    ax.set_xlabel("Cell Population", fontsize=12)
    ax.set_ylabel("Relative Frequency (%)", fontsize=12)
    ax.legend(title="Response", fontsize=10, title_fontsize=11)

    plt.tight_layout()
    output_path = os.path.join(output_dir, "boxplot.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Boxplot saved to {output_path}")
    return output_path


def run_statistical_tests(df, output_dir=None):
    """Perform Mann-Whitney U tests comparing responders vs non-responders.

    Tests each cell population independently.  Results include the
    U statistic, two-sided p-value, and a significance flag (alpha=0.05).

    Args:
        df: DataFrame from get_melanoma_miraclib_data().
        output_dir: Output directory. Defaults to project output/.

    Returns:
        pandas.DataFrame with test results.
    """
    if output_dir is None:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)

    results = []
    for population in POPULATIONS:
        pop_data = df[df["population"] == population]
        responders = pop_data[pop_data["response"] == "yes"]["percentage"]
        non_responders = pop_data[pop_data["response"] == "no"]["percentage"]

        if responders.empty or non_responders.empty:
            u_stat = None
            p_value = None
            significant = "not_tested"
        else:
            u_stat, p_value = stats.mannwhitneyu(
                responders, non_responders, alternative="two-sided"
            )
            significant = "yes" if p_value < 0.05 else "no"

        results.append({
            "population": population,
            "n_responders": len(responders),
            "n_non_responders": len(non_responders),
            "median_responders": round(responders.median(), 2),
            "median_non_responders": round(non_responders.median(), 2),
            "u_statistic": round(u_stat, 2) if u_stat is not None else None,
            "p_value": round(p_value, 6) if p_value is not None else None,
            "significant": significant,
        })

    results_df = pd.DataFrame(results)
    output_path = os.path.join(output_dir, "statistics_report.csv")
    results_df.to_csv(output_path, index=False)
    print(f"Statistics report saved to {output_path}")
    return results_df


def run(db_path=None):
    """Execute the full Part 3 analysis pipeline.

    Args:
        db_path: Optional path to the SQLite database.

    Returns:
        Tuple of (plot data DataFrame, statistics results DataFrame).
    """
    print("Part 3: Statistical analysis -- responders vs non-responders ...")
    df = get_melanoma_miraclib_data(db_path)
    print(f"  {len(df)} records for {df['sample'].nunique()} samples.")

    create_boxplot(df)
    stats_df = run_statistical_tests(df)

    significant = stats_df[stats_df["significant"] == "yes"]
    if not significant.empty:
        print("  Populations with significant differences (p < 0.05):")
        for _, row in significant.iterrows():
            print(f"    - {row['population']}: p = {row['p_value']}")
    else:
        print("  No populations showed significant differences at alpha = 0.05.")

    return df, stats_df
