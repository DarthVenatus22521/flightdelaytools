
"""Download historical hourly weather for nationwide BTS airports.

Examples
--------
Test three airports:
    uv run python examples/download_weather.py --codes DFW,DEN,PBI

Download weather for every matched airport:
    uv run python examples/download_weather.py

All data are stored separately from the three-airport study.

Source:
    https://open-meteo.com/en/docs/historical-weather-api
"""

import argparse
import time
from pathlib import Path

import pandas as pd
import requests

from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


ROOT = Path("data/nationwide")
CATALOG_PATH = ROOT / "airport_catalog.csv"
WEATHER_DIR = ROOT / "weather"
WEATHER_DIR.mkdir(parents=True, exist_ok=True)

API_URL = "https://archive-api.open-meteo.com/v1/archive"

START_DATE = "2024-12-31"
END_DATE = "2026-10-02"

VARIABLES = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "snowfall",
    "wind_speed_10m",
    "wind_gusts_10m",
    "weather_code",
]

EXPECTED_HOURS = pd.date_range(
    start=f"{START_DATE} 00:00",
    end=f"{END_DATE} 23:00",
    freq="h",
    tz="UTC",
)

REQUIRED_COLUMNS = [
    "origin",
    "weather_time_utc",
    *VARIABLES,
]


def create_session():
    """Configure an HTTP session with retries.
    
    Returns
    -------
    requests.Session
        Configured HTTP session used for historical weather API requests.
    
    Examples
    --------
    >>> session = create_session()"""
    session = requests.Session()

    retry = Retry(
        total=0,
        connect=0,
        read=0,
        status=0,
        backoff_factor=0,
        respect_retry_after_header=True,
    )

    adapter = HTTPAdapter(max_retries=retry)

    session.mount("https://", adapter)

    session.headers.update({
        "User-Agent": "FlightDelayTools/0.1"
    })

    return session


def validate_weather(weather, airport):
    """Validate hourly weather timestamps and schema.
    
    Parameters
    ----------
    weather : pandas.DataFrame
        Preaggregated nationwide historical-weather flight summaries.
    airport : str
        Three-letter airport code whose weather is requested or validated.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    >>> validate_weather(weather, "DEN")"""
    missing = set(REQUIRED_COLUMNS) - set(weather.columns)

    if missing:
        raise ValueError(
            f"{airport}: missing columns {sorted(missing)}"
        )

    if not weather["origin"].eq(airport).all():
        raise ValueError(
            f"{airport}: incorrect airport identifiers"
        )

    timestamps = pd.to_datetime(
        weather["weather_time_utc"],
        utc=True,
        errors="coerce",
    )

    if timestamps.isna().any():
        raise ValueError(
            f"{airport}: missing or invalid timestamps"
        )

    if timestamps.duplicated().any():
        raise ValueError(
            f"{airport}: duplicate hourly timestamps"
        )

    timestamps = pd.DatetimeIndex(timestamps)

    if not timestamps.equals(EXPECTED_HOURS):
        raise ValueError(
            f"{airport}: unexpected hourly coverage; "
            f"found {len(timestamps):,} hours, "
            f"expected {len(EXPECTED_HOURS):,}"
        )


def read_cached_weather(path, airport):
    """Return True if a cached Parquet file is complete.
    
    Parameters
    ----------
    path : pathlib.Path
        Path to the cached airport-weather Parquet file.
    airport : str
        Three-letter airport code whose weather is requested or validated.
    
    Returns
    -------
    bool
        True when the cached file passes weather completeness checks.
    
    Examples
    --------
    >>> complete = read_cached_weather(path, "DEN")"""
    if not path.is_file():
        return False

    try:
        weather = pd.read_parquet(path)
        validate_weather(weather, airport)
        return True

    except (
        OSError,
        ValueError,
        KeyError,
        ImportError,
    ):
        return False


def download_airport_weather(
    session,
    airport,
    latitude,
    longitude,
):
    """Retrieve and validate hourly weather for one airport.
    
    Parameters
    ----------
    session : requests.Session
        HTTP session used to retrieve historical weather observations.
    airport : str
        Three-letter origin airport code for the weather record.
    latitude : float
        Airport latitude in decimal degrees.
    longitude : float
        Airport longitude in decimal degrees.
    
    Returns
    -------
    pandas.DataFrame
        Hourly historical weather observations for the requested airport.
    
    Examples
    --------
    >>> hourly_weather = download_airport_weather(session, "DEN", 39.8561, -104.6737)"""
    params = {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "start_date": START_DATE,
        "end_date": END_DATE,
        "hourly": ",".join(VARIABLES),
        "timezone": "UTC",
    }

    response = session.get(
        API_URL,
        params=params,
        timeout=(10, 20),
    )

    response.raise_for_status()
    payload = response.json()

    if payload.get("error"):
        raise ValueError(
            f"{airport}: {payload.get('reason', 'API error')}"
        )

    if "hourly" not in payload:
        raise ValueError(
            f"{airport}: response missing hourly data"
        )

    hourly = payload["hourly"]

    missing = set(VARIABLES + ["time"]) - set(hourly)

    if missing:
        raise ValueError(
            f"{airport}: missing API fields {sorted(missing)}"
        )

    weather = pd.DataFrame(hourly)

    weather = weather.rename(
        columns={"time": "weather_time_utc"}
    )

    weather["weather_time_utc"] = pd.to_datetime(
        weather["weather_time_utc"],
        utc=True,
    )

    weather["origin"] = airport

    weather = weather[REQUIRED_COLUMNS]

    validate_weather(weather, airport)

    return weather


def save_weather(weather, path):
    """Atomically save one airport's validated weather.
    
    Parameters
    ----------
    weather : pandas.DataFrame
        Preaggregated nationwide historical-weather flight summaries.
    path : pathlib.Path
        Destination Parquet file path.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    >>> save_weather(hourly_weather, path)"""
    temporary = path.with_suffix(".parquet.part")

    temporary.unlink(missing_ok=True)

    try:
        weather.to_parquet(
            temporary,
            index=False,
            compression="zstd",
        )

        temporary.replace(path)

    finally:
        temporary.unlink(missing_ok=True)


def main(codes=None, limit=None, pause=0.5):
    """Download missing or incomplete airport weather files.
    
    Parameters
    ----------
    codes : str or None, optional
        Optional comma-separated airport codes to include; None selects all. Default is ``None``.
    limit : int or None, optional
        Optional upper bound on airports processed in this invocation. Default is ``None``.
    pause : float, optional
        Delay in seconds between airport requests. Default is ``0.5``.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/download_weather.py"""
    if not CATALOG_PATH.is_file():
        raise FileNotFoundError(
            f"Airport catalog not found: {CATALOG_PATH}"
        )

    catalog = pd.read_csv(CATALOG_PATH)

    catalog = catalog.loc[
        catalog["status"].eq("matched")
    ].copy()

    catalog = catalog.sort_values(
        "flights",
        ascending=False,
    )

    if codes is not None:
        requested = {
            code.strip().upper()
            for code in codes.split(",")
            if code.strip()
        }

        available = set(catalog["origin"])
        missing = requested - available

        if missing:
            raise ValueError(
                f"Unknown or unmatched airports: "
                f"{sorted(missing)}"
            )

        catalog = catalog.loc[
            catalog["origin"].isin(requested)
        ]

    if limit is not None:
        if limit < 1:
            raise ValueError(
                "--limit-airports must be positive"
            )

        catalog = catalog.head(limit)

    if catalog.empty:
        raise ValueError(
            "No airports selected for download"
        )

    session = create_session()

    downloaded = 0
    cached = 0
    failed = []
    missing_weather = 0

    total = len(catalog)

    print("\nNATIONWIDE WEATHER DOWNLOAD")
    print(f"Selected airports: {total}")
    print(f"Expected hours per airport: {len(EXPECTED_HOURS):,}")
    print(f"UTC coverage: {START_DATE} to {END_DATE}")
    print(f"Output: {WEATHER_DIR}\n")

    try:
        for number, row in enumerate(
            catalog.itertuples(index=False),
            start=1,
        ):
            airport = row.origin

            path = (
                WEATHER_DIR
                / f"{airport}_weather.parquet"
            )

            print(
                f"[{number}/{total}] {airport}",
                flush=True,
            )

            if read_cached_weather(path, airport):
                cached += 1
                print("  Cached file validated; skipping")
                continue

            try:
                weather = download_airport_weather(
                    session,
                    airport,
                    row.latitude,
                    row.longitude,
                )

                save_weather(weather, path)

                missing = int(
                    weather[VARIABLES]
                    .isna()
                    .sum()
                    .sum()
                )

                missing_weather += missing
                downloaded += 1

                print(
                    f"  Saved {len(weather):,} hours; "
                    f"missing weather values: {missing:,}"
                )

            
            except requests.HTTPError as exc:
                status_code = (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                )

                if status_code == 429:
                    print(
                        "\nOpen-Meteo rate limit reached. "
                        "Stopping additional requests."
                    )

                    retry_after = exc.response.headers.get(
                        "Retry-After"
                    )

                    if retry_after:
                        print(
                            f"Provider Retry-After: {retry_after}"
                        )

                    failed.append(
                        (airport, "HTTP 429: rate limited")
                    )
                    break

                failed.append((airport, str(exc)))
                print(f"  FAILED: {exc}")

            except (
                requests.RequestException,
                ValueError,
                OSError,
            ) as exc:
                failed.append((airport, str(exc)))
                print(f"  FAILED: {exc}")


            # Avoid sending a burst of requests.
            if number < total and pause > 0:
                time.sleep(pause)

    finally:
        session.close()

    complete = downloaded + cached

    print("\n" + "=" * 55)
    print("NATIONWIDE WEATHER SUMMARY")
    print("=" * 55)
    print(f"Selected airports: {total}")
    print(f"New downloads: {downloaded}")
    print(f"Validated cached files: {cached}")
    print(f"Complete airports: {complete}/{total}")
    print(f"Failures: {len(failed)}")
    print(
        "Missing values in new downloads: "
        f"{missing_weather:,}"
    )

    if failed:
        print("\nFailed airports:")
        for airport, message in failed:
            print(f"  {airport}: {message}")

    print(f"\nOutput directory: {WEATHER_DIR}")

    if failed:
        raise SystemExit(
            "Some airports failed. Rerun to retry "
            "without downloading completed airports."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--codes",
        default=None,
        help="Comma-separated codes, e.g. DFW,DEN,PBI",
    )

    parser.add_argument(
        "--limit-airports",
        type=int,
        default=None,
        help="Download only the first N airports",
    )

    parser.add_argument(
        "--pause",
        type=float,
        default=0.5,
        help="Seconds between requests (default 0.5)",
    )

    args = parser.parse_args()

    main(
        codes=args.codes,
        limit=args.limit_airports,
        pause=args.pause,
    )
