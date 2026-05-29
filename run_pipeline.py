"""Pipeline orchestrator.

Executes Parts 2 through 4 of the analysis pipeline sequentially.
Assumes the database has already been created by load_data.py.
"""

import sys

from src.pipeline import analysis, statistics, subset


def main():
    """Run all analysis steps in order."""
    print("=" * 60)
    print("Teiko Clinical Trial Analysis Pipeline")
    print("=" * 60)
    print()

    try:
        analysis.run()
        print()
        statistics.run()
        print()
        subset.run()
    except Exception as exc:
        print(f"\nPipeline failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print()
    print("=" * 60)
    print("Pipeline complete. All outputs saved to output/")
    print("=" * 60)


if __name__ == "__main__":
    main()
