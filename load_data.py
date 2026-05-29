"""Load clinical trial data from CSV into a normalized SQLite database.

This script initializes the relational schema (subjects, samples, cell_counts)
and populates all tables from cell-count.csv.  It is designed to be executed
directly from the project root:

    python load_data.py

The resulting database file (teiko.db) is written to the same directory.
"""

import csv
import os
import sqlite3
import sys

DB_NAME = "teiko.db"
CSV_NAME = "cell-count.csv"
POPULATIONS = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS subjects (
    subject_id  TEXT PRIMARY KEY,
    condition   TEXT NOT NULL,
    age         INTEGER,
    sex         TEXT
);

CREATE TABLE IF NOT EXISTS samples (
    sample_id                   TEXT PRIMARY KEY,
    subject_id                  TEXT NOT NULL,
    project                     TEXT NOT NULL,
    treatment                   TEXT,
    response                    TEXT,
    sample_type                 TEXT,
    time_from_treatment_start   INTEGER,
    FOREIGN KEY (subject_id) REFERENCES subjects (subject_id)
);

CREATE TABLE IF NOT EXISTS cell_counts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sample_id   TEXT NOT NULL,
    population  TEXT NOT NULL,
    count       INTEGER NOT NULL,
    FOREIGN KEY (sample_id) REFERENCES samples (sample_id),
    UNIQUE (sample_id, population),
    CHECK (count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_samples_subject
    ON samples (subject_id);
CREATE INDEX IF NOT EXISTS idx_samples_project
    ON samples (project);
CREATE INDEX IF NOT EXISTS idx_samples_treatment
    ON samples (treatment);
CREATE INDEX IF NOT EXISTS idx_samples_response
    ON samples (response);
CREATE INDEX IF NOT EXISTS idx_samples_type_time
    ON samples (sample_type, time_from_treatment_start);
CREATE INDEX IF NOT EXISTS idx_subjects_condition
    ON subjects (condition);
CREATE INDEX IF NOT EXISTS idx_cell_counts_sample
    ON cell_counts (sample_id);
CREATE INDEX IF NOT EXISTS idx_cell_counts_population
    ON cell_counts (population);
"""


def _resolve_path(filename):
    """Resolve a filename relative to the script's directory."""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def initialize_database(db_path):
    """Drop existing tables and create a fresh schema.

    Args:
        db_path: Absolute path for the SQLite database file.

    Returns:
        A new sqlite3.Connection with foreign keys enabled.
    """
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cursor = conn.cursor()
    # Drop in reverse dependency order to respect FK constraints.
    cursor.execute("DROP TABLE IF EXISTS cell_counts")
    cursor.execute("DROP TABLE IF EXISTS samples")
    cursor.execute("DROP TABLE IF EXISTS subjects")
    cursor.executescript(SCHEMA_SQL)
    conn.commit()
    return conn


def load_csv(csv_path, conn):
    """Read cell-count.csv and insert rows into the normalized tables.

    The CSV is read once; subjects are deduplicated in-memory before
    insertion.  Cell count columns are unpivoted into individual rows
    in the cell_counts table.

    Args:
        csv_path: Path to the source CSV file.
        conn: Active SQLite connection with the schema already created.
    """
    cursor = conn.cursor()
    seen_subjects = set()
    subject_rows = []
    sample_rows = []
    cell_count_rows = []

    with open(csv_path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            subject_id = row["subject"]
            if subject_id not in seen_subjects:
                seen_subjects.add(subject_id)
                subject_rows.append((
                    subject_id,
                    row["condition"],
                    int(row["age"]) if row["age"] else None,
                    row["sex"] if row["sex"] else None,
                ))

            sample_id = row["sample"]
            treatment = row["treatment"] if row["treatment"] else None
            response = row["response"] if row["response"] else None
            time_val = (
                int(row["time_from_treatment_start"])
                if row["time_from_treatment_start"]
                else None
            )

            sample_rows.append((
                sample_id,
                subject_id,
                row["project"],
                treatment,
                response,
                row["sample_type"] if row["sample_type"] else None,
                time_val,
            ))

            for population in POPULATIONS:
                count_val = int(row[population]) if row[population] else 0
                cell_count_rows.append((sample_id, population, count_val))

    cursor.executemany(
        "INSERT INTO subjects (subject_id, condition, age, sex) VALUES (?, ?, ?, ?)",
        subject_rows,
    )
    cursor.executemany(
        "INSERT INTO samples "
        "(sample_id, subject_id, project, treatment, response, sample_type, "
        "time_from_treatment_start) VALUES (?, ?, ?, ?, ?, ?, ?)",
        sample_rows,
    )
    cursor.executemany(
        "INSERT INTO cell_counts (sample_id, population, count) VALUES (?, ?, ?)",
        cell_count_rows,
    )
    conn.commit()

    print(f"Loaded {len(subject_rows)} subjects")
    print(f"Loaded {len(sample_rows)} samples")
    print(f"Loaded {len(cell_count_rows)} cell count records")


def main():
    """Entry point: initialize the database and load CSV data."""
    db_path = _resolve_path(DB_NAME)
    csv_path = _resolve_path(CSV_NAME)

    if not os.path.exists(csv_path):
        print(f"Error: {csv_path} not found.", file=sys.stderr)
        sys.exit(1)

    print(f"Initializing database at {db_path} ...")
    conn = initialize_database(db_path)

    print(f"Loading data from {csv_path} ...")
    load_csv(csv_path, conn)

    conn.close()
    print("Database created successfully.")


if __name__ == "__main__":
    main()
