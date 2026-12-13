
"""Combine monthly BTS CSV files into one dataset."""

from pathlib import Path
import pandas as pd

from flightdelaytools import load_flight_data, clean_flight_data


def combine_months(
    input_directory="data/monthly",
    output_file="data/airport_data_combined.csv"
):
    directory = Path(input_directory)
    files = sorted(directory.glob("*.csv"))

    if not files:
        raise FileNotFoundError(
            f"No CSV files found in {directory}"
        )

    frames = []

    for file in files:
        print(f"Loading {file.name}")

        df = load_flight_data(file)
        frames.append(df)

        print(f"  Loaded {len(df):,} records")

    combined = pd.concat(
        frames,
        ignore_index=True
    )

    # Remove duplicate records only when entire
    # rows are identical. Preserve legitimate flights.

    cleaned = clean_flight_data(combined)

    print(
        "\nDate range:",
        cleaned["flight_date"].min(),
        "to",
        cleaned["flight_date"].max()
    )

    print(f"Total records: {len(cleaned):,}")

    output = Path(output_file)
    output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Save the original-column combined data so
    # quickstart.py can clean it consistently.
    combined.to_csv(output, index=False)

    print(f"Saved combined data to {output}")

    return cleaned


if __name__ == "__main__":
    combine_months()
