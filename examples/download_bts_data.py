
"""Download nationwide BTS on-time performance data.

Run:
    uv run python examples/download_bts_data.py --limit-months 1
    uv run python examples/download_bts_data.py

Period: January 2025 through September 2026.
Source: https://transtats.bts.gov/PREZIP/

The original three-airport data are never modified.
"""

import argparse
import shutil
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


MONTHS = (
    [(2025, month) for month in range(1, 13)]
    + [(2026, month) for month in range(1, 10)]
)

BASE_URL = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_"
    "1987_present_{year}_{month}.zip"
)

ROOT = Path("data/nationwide")
DOWNLOAD_DIR = ROOT / "downloads"
MONTHLY_DIR = ROOT / "monthly"

# Reuse the original cached downloads when available.
OLD_CACHE_DIR = Path("data/downloads")

CHUNK_SIZE = 100_000

# All fields required for cleaning, exploratory analysis,
# cancellations, weather matching, and model training.
COLUMNS = [
    "FlightDate",
    "Reporting_Airline",
    "Origin",
    "Dest",
    "CRSDepTime",
    "CRSArrTime",
    "DepDelay",
    "ArrDelay",
    "Cancelled",
    "CancellationCode",
    "Diverted",
    "CarrierDelay",
    "WeatherDelay",
    "NASDelay",
    "SecurityDelay",
    "LateAircraftDelay",
    "Distance",
]

REQUIRED_COLUMNS = {
    "FlightDate",
    "Reporting_Airline",
    "Origin",
    "Dest",
    "CRSDepTime",
    "ArrDelay",
    "Cancelled",
    "Diverted",
}


def download_month(year, month):
    """Return a validated local BTS ZIP file.
    
    Parameters
    ----------
    year : int
        Calendar year of the requested BTS reporting month.
    month : int
        Calendar month (1–12) of the requested BTS data.
    
    Returns
    -------
    pathlib.Path
        Cached or newly downloaded and validated BTS monthly ZIP path.
    
    Examples
    --------
    >>> zip_path = download_month(2025, 1)"""
    filename = f"{year}_{month:02d}.zip"

    # The existing three-airport pipeline downloaded
    # full nationwide BTS ZIPs before filtering.
    old_file = OLD_CACHE_DIR / filename

    if old_file.is_file():
        try:
            with zipfile.ZipFile(old_file) as archive:
                if archive.testzip() is None:
                    print("  Reusing original cached ZIP")
                    return old_file
        except (OSError, zipfile.BadZipFile):
            pass

    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    destination = DOWNLOAD_DIR / filename

    if destination.is_file():
        try:
            with zipfile.ZipFile(destination) as archive:
                if archive.testzip() is None:
                    print("  Using nationwide cached ZIP")
                    return destination
        except (OSError, zipfile.BadZipFile):
            pass

        destination.unlink()

    url = BASE_URL.format(year=year, month=month)
    temporary = destination.with_suffix(".zip.part")
    temporary.unlink(missing_ok=True)

    print(f"  Downloading {url}")

    try:
        request = Request(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
        )

        with urlopen(request, timeout=180) as response:
            with temporary.open("wb") as output:
                shutil.copyfileobj(response, output)

        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise ValueError("Downloaded ZIP is corrupt")

        temporary.replace(destination)

    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    return destination


def process_month(zip_path, output_path):
    """Convert one BTS ZIP to a compressed Parquet file.
    
    Parameters
    ----------
    zip_path : str or pathlib.Path
        BTS source ZIP archive containing monthly CSV data.
    output_path : str or pathlib.Path
        Destination file path for extracted monthly records.
    
    Returns
    -------
    tuple[int, int]
        Number of extracted flight rows and distinct origin airports.
    
    Examples
    --------
    >>> flights, airports = process_month(zip_path, output_path)"""
    temporary = output_path.with_suffix(".parquet.part")
    temporary.unlink(missing_ok=True)

    writer = None
    total_rows = 0
    airports = set()

    try:
        with zipfile.ZipFile(zip_path) as archive:
            csv_files = [
                name
                for name in archive.namelist()
                if name.lower().endswith(".csv")
                and not name.startswith("__MACOSX/")
            ]

            if len(csv_files) != 1:
                raise ValueError(
                    f"Expected one CSV in {zip_path.name}; "
                    f"found {len(csv_files)}"
                )

            with archive.open(csv_files[0]) as source:
                reader = pd.read_csv(
                    source,
                    usecols=lambda name: name in COLUMNS,
                    dtype=str,
                    chunksize=CHUNK_SIZE,
                    keep_default_na=False,
                )

                missing = REQUIRED_COLUMNS - set(
                    reader._engine.names
                )
                if missing:
                    raise ValueError(
                        f"Missing BTS fields: {sorted(missing)}"
                    )

                for chunk in reader:
                    # Keep a consistent schema across months.
                    chunk = chunk.reindex(
                        columns=COLUMNS,
                        fill_value="",
                    )

                    # Blank strings represent missing values.
                    chunk = chunk.replace("", None)

                    airports.update(
                        chunk["Origin"].dropna().unique()
                    )

                    # Keep all fields as strings on disk.
                    # clean_flight_data() performs numeric
                    # conversion when the data are analyzed.
                    table = pa.Table.from_pandas(
                        chunk,
                        preserve_index=False,
                        schema=pa.schema([
                            pa.field(column, pa.string())
                            for column in COLUMNS
                        ]),
                    )

                    if writer is None:
                        writer = pq.ParquetWriter(
                            temporary,
                            table.schema,
                            compression="zstd",
                        )

                    writer.write_table(table)
                    total_rows += len(chunk)

        if total_rows == 0:
            raise ValueError("No flight records found")

        writer.close()
        writer = None

        temporary.replace(output_path)

    except Exception:
        if writer is not None:
            writer.close()
        temporary.unlink(missing_ok=True)
        raise

    return total_rows, len(airports)


def main(limit_months=None):
    """Create nationwide monthly flight datasets.
    
    Parameters
    ----------
    limit_months : int or None, optional
        Optional limit on the number of reporting months to process. Default is ``None``.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/download_bts_data.py"""
    MONTHLY_DIR.mkdir(parents=True, exist_ok=True)

    months = (
        MONTHS[:limit_months]
        if limit_months is not None
        else MONTHS
    )

    completed = 0
    failed = []

    for year, month in months:
        period = f"{year}_{month:02d}"
        output_path = MONTHLY_DIR / f"{period}.parquet"

        print(f"\nProcessing {year}-{month:02d}")

        if output_path.is_file() and output_path.stat().st_size > 0:
            try:
                metadata = pq.ParquetFile(output_path).metadata
                if metadata.num_rows > 0:
                    print(
                        f"  Existing file: "
                        f"{metadata.num_rows:,} records"
                    )
                    completed += 1
                    continue
            except (OSError, ValueError):
                pass

            output_path.unlink()

        try:
            zip_path = download_month(year, month)
            count, airport_count = process_month(
                zip_path,
                output_path,
            )

            completed += 1

            print(f"  Flights saved: {count:,}")
            print(f"  Departure airports: {airport_count}")
            print(
                f"  Parquet size: "
                f"{output_path.stat().st_size / 1024**2:.1f} MB"
            )

        except Exception as exc:
            failed.append(period)
            print(f"  FAILED: {exc}")

    print("\n" + "=" * 50)
    print("NATIONWIDE BTS DOWNLOAD SUMMARY")
    print(f"Months completed: {completed}/{len(months)}")
    print(f"Failed months: {failed or 'None'}")
    print(f"Output directory: {MONTHLY_DIR}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--limit-months",
        type=int,
        default=None,
        help="Process only the first N months for testing.",
    )
    args = parser.parse_args()

    main(limit_months=args.limit_months)
