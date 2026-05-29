# Teiko Clinical Trial Analysis

Analysis of immune cell population data from Bob Loblaw's clinical trial evaluating the drug candidate **miraclib**. This project loads clinical trial cell count data into a normalized SQLite database, computes cell population frequencies, performs statistical comparisons between treatment responders and non-responders, and provides an interactive dashboard for exploring results.

## Quick Start (GitHub Codespaces)

```bash
make setup      # Create .venv and install Python dependencies
make pipeline   # Run the full data pipeline (Parts 1-4)
make dashboard  # Launch the interactive dashboard at http://localhost:8050
```

## Requirements

- Python 3.9+
- Dependencies listed in `requirements.txt`
- `make setup` creates a local `.venv` and installs dependencies there with `python -m pip`. This keeps the project isolated from the global Python installation while still using standard pip packaging.

If you are running commands manually instead of using `make`, activate the virtual environment first:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Project Structure

```
teiko_techincal_assestment/
    cell-count.csv           # Source data
    load_data.py             # Part 1: Database initialization and data loading
    run_pipeline.py          # Orchestrates Parts 2-4
    requirements.txt         # Python dependencies
    Makefile                 # Build targets: setup, pipeline, dashboard
    README.md                # This file
    src/
        pipeline/
            analysis.py      # Part 2: Cell population frequency computation
            statistics.py    # Part 3: Responder vs non-responder comparison
            subset.py        # Part 4: Baseline subset analysis
        utils/
            db.py            # Database connection utility
        ui/
            dashboard.py     # Interactive Dash dashboard
    output/                  # Generated outputs (created by pipeline)
        summary_table.csv    # Part 2: Frequency table
        boxplot.png          # Part 3: Boxplot visualization
        statistics_report.csv# Part 3: Mann-Whitney U test results
        baseline_samples.csv # Part 4: Filtered sample list
        subset_report.csv    # Part 4: Project/response/gender breakdown
```

## Database Schema

The CSV data is normalized into three relational tables in SQLite (`teiko.db`):

### subjects
| Column     | Type    | Description                         |
|------------|---------|-------------------------------------|
| subject_id | TEXT PK | Unique subject identifier           |
| condition  | TEXT    | Disease condition (melanoma, etc.)   |
| age        | INTEGER | Subject age                         |
| sex        | TEXT    | M or F                              |

### samples
| Column                      | Type    | Description                          |
|-----------------------------|---------|--------------------------------------|
| sample_id                   | TEXT PK | Unique sample identifier             |
| subject_id                  | TEXT FK | References subjects.subject_id       |
| project                     | TEXT    | Project identifier (prj1, prj2, ...) |
| treatment                   | TEXT    | Drug treatment (miraclib, phauximab)  |
| response                    | TEXT    | Treatment response (yes/no)          |
| sample_type                 | TEXT    | Sample type (PBMC)                   |
| time_from_treatment_start   | INTEGER | Days since treatment start           |

### cell_counts
| Column     | Type        | Description                       |
|------------|-------------|-----------------------------------|
| id         | INTEGER PK  | Auto-incrementing row identifier  |
| sample_id  | TEXT FK     | References samples.sample_id      |
| population | TEXT        | Cell population name              |
| count      | INTEGER     | Observed cell count               |

### Design Rationale

1. **Normalization avoids redundancy.** Subject demographics (age, sex, condition) are stored once in `subjects`, not repeated across every sample row. This eliminates update anomalies and reduces storage.

2. **Unpivoted cell counts enable flexible analytics.** Rather than storing five fixed columns (b_cell, cd8_t_cell, ...), the `cell_counts` table stores one row per population per sample. This means:
   - Adding new cell populations requires no schema changes.
   - Aggregations, filters, and GROUP BY operations work naturally without dynamic column references.
   - Statistical comparisons across populations use standard SQL rather than column pivoting.

3. **Indexes on filter columns keep queries fast.** Indexes on `treatment`, `response`, `project`, and `population` ensure that the subset queries in Parts 3-4 remain efficient even with thousands of projects and millions of samples.

4. **Scalability.** With hundreds of projects and thousands of samples, this schema keeps subject data compact (one row per subject), sample metadata lean (one row per sample), and cell counts granular. Foreign keys enforce referential integrity. The design supports adding new data types (e.g., gene expression panels) as additional normalized tables without restructuring existing ones.

## Pipeline Details

### Part 1: Data Management
`load_data.py` reads `cell-count.csv`, creates the SQLite schema, and populates all three tables. The five cell population columns are unpivoted into the `cell_counts` table during loading.

### Part 2: Data Overview
Computes the relative frequency (percentage) of each cell population within each sample. The total cell count is the sum across all five populations. Output: `output/summary_table.csv`.

### Part 3: Statistical Analysis
Filters to melanoma PBMC patients on miraclib, then:
- Generates a boxplot comparing responder vs non-responder frequency distributions for each cell population (`output/boxplot.png`).
- Runs a two-sided Mann-Whitney U test per population to assess whether differences are statistically significant (`output/statistics_report.csv`).

The Mann-Whitney U test was chosen because it is non-parametric and does not assume normally distributed data, which is appropriate for biological cell count proportions.

### Part 4: Subset Analysis
Identifies baseline (day 0) melanoma PBMC samples treated with miraclib and reports:
- Number of samples per project
- Number of responder vs non-responder subjects
- Number of male vs female subjects

Output: `output/subset_report.csv` and `output/baseline_samples.csv`.

## Dashboard

The interactive dashboard is built with [Dash](https://dash.plotly.com/) and runs at **http://localhost:8050**.

It provides four tabs:
1. **Data Overview** -- Searchable, sortable frequency summary table
2. **Response Comparison** -- Interactive boxplots with population filters
3. **Statistical Tests** -- Mann-Whitney U results with significance visualization
4. **Subset Analysis** -- Baseline sample breakdowns with pie and bar charts

Launch with:
```bash
make dashboard
```

Dashboard URL: [http://localhost:8050](http://localhost:8050)

## Code Design

The codebase follows a modular structure separating concerns:

- **`src/utils/`** -- Shared infrastructure (database connections).
- **`src/pipeline/`** -- Each analysis part is an independent module with a `run()` entry point, making them testable and composable.
- **`src/ui/`** -- Presentation layer decoupled from analysis logic. The dashboard reads from the database and pre-computed outputs, so it can run independently of the pipeline.
- **`load_data.py`** and **`run_pipeline.py`** are thin entry points in the root directory for direct execution.

This separation means new analyses can be added as modules in `src/pipeline/` without modifying existing code, and the dashboard can be extended with new tabs independently.
