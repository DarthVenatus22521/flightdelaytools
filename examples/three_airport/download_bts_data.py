
"""Download BTS monthly flight data for selected airports.

Run:
    uv run python examples/download_bts_data.py

Source:
    https://transtats.bts.gov/PREZIP/
"""

from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import shutil
import zipfile

import pandas as pd


# -----------------------------------------------
# Configuration
# -----------------------------------------------
AIRPORTS = {"DFW", "DEN", "SLC"}

# Full year of 2025 + available 2026 months.
MONTHS = (
    [(2025, m) for m in range(1, 13)]
    + [(2026, m) for m in range(1, 10)]
)

BASE_URL = (
    "https://transtats.bts.gov/PREZIP/"
    "On_Time_Reporting_Carrier_On_Time_Performance_"
    "1987_present_{year}_{month}.zip"
)

OUTPUT_DIR = Path("data/monthly")
CACHE_DIR = Path("data/downloads")

CHUNK_SIZE = 100_000


def download_zip(year, month):
    """Download the official BTS ZIP, using a local cache.
    
    Parameters
    ----------
    year : int
        Calendar year of the requested BTS reporting month.
    month : int
        Calendar month (1–12) of the requested BTS data.
    
    Returns
    -------
    pathlib.Path
        Existing or downloaded BTS ZIP archive path.
    
    Examples
    --------
    >>> archive = download_zip(2025, 1)"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    destination = CACHE_DIR / f"{year}_{month:02d}.zip"

    if destination.exists():
        try:
            with zipfile.ZipFile(destination) as archive:
                if archive.testzip() is None:
                    print("  Using cached ZIP")
                    return destination
        except zipfile.BadZipFile:
            pass

        destination.unlink()

    url = BASE_URL.format(year=year, month=month)
    temporary = destination.with_suffix(".part")

    print(f"  Downloading {url}")

    request = Request(
        url,
        headers={"User-Agent": "Mozilla/5.0"}
    )

    try:
        with urlopen(request, timeout=120) as response:
            with temporary.open("wb") as output:
                shutil.copyfileobj(response, output)

        with zipfile.ZipFile(temporary) as archive:
            if archive.testzip() is not None:
                raise ValueError("Corrupt ZIP download")

        temporary.replace(destination)
        return destination

    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def extract_airports(zip_path, output_path):
    """Extract selected origin airports using chunked CSV reads.
    
    Parameters
    ----------
    zip_path : str or pathlib.Path
        BTS source ZIP archive containing monthly CSV data.
    output_path : str or pathlib.Path
        Destination file path for extracted monthly records.
    
    Returns
    -------
    int
        Number of selected-origin flight records written to CSV.
    
    Examples
    --------
    >>> rows_written = extract_airports(archive, output_path)"""
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    temporary = output_path.with_suffix(".part")
    temporary.unlink(missing_ok=True)

    rows_saved = 0
    wrote_header = False

    try:
        with zipfile.ZipFile(zip_path) as archive:
            csv_files = [
                name for name in archive.namelist()
                if name.lower().endswith(".csv")
                and not name.startswith("__MACOSX/")
            ]

            if len(csv_files) != 1:
                raise ValueError(
                    f"Expected one CSV in {zip_path.name}, "
                    f"found {len(csv_files)}"
                )

            with archive.open(csv_files[0]) as source:
                reader = pd.read_csv(
                    source,
                    chunksize=CHUNK_SIZE,
                    low_memory=False
                )

                for chunk in reader:
                    if "Origin" not in chunk.columns:
                        raise ValueError(
                            "Missing Origin column in BTS data"
                        )

                    selected = chunk.loc[
                        chunk["Origin"].isin(AIRPORTS)
                    ]

                    if not selected.empty:
                        selected.to_csv(
                            temporary,
                            mode="a",
                            index=False,
                            header=not wrote_header
                        )

                        wrote_header = True
                        rows_saved += len(selected)

        if not wrote_header:
            raise ValueError("No matching airport records found")

        temporary.replace(output_path)

    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    return rows_saved


def main():
    """Run the script’s command-line workflow.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/three_airport/download_bts_data.py"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    successful = 0
    failed = []

    for year, month in MONTHS:
        output_path = (
            OUTPUT_DIR / f"{year}_{month:02d}.csv"
        )

        print(f"\nProcessing {year}-{month:02d}")

        if output_path.exists() and output_path.stat().st_size > 0:
            print("  CSV already exists; skipping")
            successful += 1
            continue

        try:
            zip_path = download_zip(year, month)

            count = extract_airports(
                zip_path,
                output_path
            )

            successful += 1
            print(f"  Saved {count:,} airport records")

        except (HTTPError, URLError, OSError, ValueError,
                zipfile.BadZipFile, pd.errors.ParserError) as exc:
            print(f"  FAILED: {exc}")
            failed.append(f"{year}-{month:02d}")

    print("\n" + "=" * 45)
    print(f"Successful months: {successful}/{len(MONTHS)}")
    print(f"Failed months: {failed or 'None'}")
    print(f"CSV output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
