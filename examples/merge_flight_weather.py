
"""Merge nationwide BTS flights with cached historical weather.

Run:
    uv run python examples/merge_flight_weather.py

All original flight records are retained. Missing weather
is explicitly identified rather than imputed or deleted.
"""

from pathlib import Path

import pandas as pd


ROOT = Path("data/nationwide")
MONTHLY_DIR = ROOT / "monthly"
WEATHER_DIR = ROOT / "weather"
CATALOG_PATH = ROOT / "airport_catalog.csv"
OUTPUT_DIR = ROOT / "processed"

WEATHER_COLUMNS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "rain",
    "snowfall",
    "wind_speed_10m",
    "wind_gusts_10m",
    "weather_code",
]


def create_utc_timestamps(flights, timezones):
    """Convert local scheduled departures to UTC by airport.
    
    Parameters
    ----------
    flights : pandas.DataFrame
        BTS flight observations, including dates, times, and origin codes.
    timezones : dict[str, str]
        Origin-airport code to IANA time-zone name mapping.
    
    Returns
    -------
    pandas.DataFrame
        Flight rows with UTC scheduled-departure and hourly weather-join timestamps.
    
    Examples
    --------
    >>> timestamped = create_utc_timestamps(flights, timezones)"""
    data = flights.copy()

    dates = pd.to_datetime(
        data["FlightDate"],
        format="mixed",
        errors="coerce",
    )

    times = pd.to_numeric(
        data["CRSDepTime"],
        errors="coerce",
    )

    hours = times // 100
    minutes = times % 100

    valid = (
        dates.notna()
        & times.notna()
        & (times >= 0)
        & (times <= 2400)
        & minutes.between(0, 59)
        & (
            hours.between(0, 23)
            | (times == 2400)
        )
    )

    local = (
        dates
        + pd.to_timedelta(
            hours.where(valid), unit="h"
        )
        + pd.to_timedelta(
            minutes.where(valid), unit="m"
        )
    )

    utc = pd.Series(
        pd.NaT,
        index=data.index,
        dtype="datetime64[ns, UTC]",
    )

    for airport, indices in data.groupby("Origin").groups.items():
        timezone = timezones.get(airport)

        if not timezone:
            continue

        airport_local = local.loc[indices]

        localized = airport_local.dt.tz_localize(
            timezone,
            ambiguous="NaT",
            nonexistent="NaT",
        )

        utc.loc[indices] = localized.dt.tz_convert("UTC")

    data["scheduled_departure_utc"] = utc
    data["weather_time_utc"] = utc.dt.floor("h")

    return data


def load_month_weather(flights):
    """Load the relevant cached weather hours for one month.
    
    Parameters
    ----------
    flights : pandas.DataFrame
        BTS flight observations, including dates, times, and origin codes.
    
    Returns
    -------
    tuple[pandas.DataFrame, set[str]]
        Relevant weather observations and airport codes with available weather files.
    
    Examples
    --------
    >>> month_weather, available = load_month_weather(timestamped)"""
    frames = []
    available_airports = set()

    for airport, group in flights.groupby("Origin"):
        path = WEATHER_DIR / f"{airport}_weather.parquet"

        if not path.is_file():
            continue

        hours = group["weather_time_utc"].dropna()

        if hours.empty:
            continue

        weather = pd.read_parquet(
            path,
            columns=["weather_time_utc", *WEATHER_COLUMNS],
        )

        weather["weather_time_utc"] = pd.to_datetime(
            weather["weather_time_utc"],
            utc=True,
        )

        weather = weather.loc[
            weather["weather_time_utc"].between(
                hours.min(), hours.max()
            )
        ].copy()

        weather["Origin"] = airport

        keys = ["Origin", "weather_time_utc"]

        if weather.duplicated(keys).any():
            raise ValueError(
                f"Duplicate weather timestamps for {airport}"
            )

        available_airports.add(airport)

        if not weather.empty:
            frames.append(weather)

    if not frames:
        raise ValueError(
            "No matching cached weather files found."
        )

    combined = pd.concat(
        frames,
        ignore_index=True,
    )

    return combined, available_airports


def merge_month(path, timezones):
    """Merge one month and save the validated result.
    
    Parameters
    ----------
    path : pathlib.Path
        Raw nationwide monthly BTS Parquet file path.
    timezones : dict[str, str]
        Origin-airport code to IANA time-zone name mapping.
    
    Returns
    -------
    dict[str, int | float | str]
        Quality-control counts and weather-match rate for the processed month.
    
    Examples
    --------
    >>> summary = merge_month(month_path, timezones)"""
    period = path.stem
    output = OUTPUT_DIR / f"{period}.parquet"

    print(f"\nProcessing {period}", flush=True)

    flights = pd.read_parquet(path)

    original_count = len(flights)

    flights = create_utc_timestamps(
        flights, timezones
    )

    weather, available_airports = load_month_weather(
        flights
    )

    merged = flights.merge(
        weather,
        on=["Origin", "weather_time_utc"],
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    if len(merged) != original_count:
        raise AssertionError(
            f"{period}: flight count changed during merge"
        )

    matched = merged["_merge"].eq("both")

    missing_timestamp = (
        merged["weather_time_utc"].isna()
    )

    missing_airport_weather = (
        ~merged["Origin"].isin(available_airports)
    )

    merged["weather_status"] = "matched"

    merged.loc[
        ~matched, "weather_status"
    ] = "hour_not_found"

    merged.loc[
        missing_airport_weather, "weather_status"
    ] = "airport_weather_unavailable"

    merged.loc[
        missing_timestamp, "weather_status"
    ] = "invalid_or_ambiguous_departure_time"

    merged["weather_matched"] = matched

    merged = merged.drop(columns="_merge")

    temporary = output.with_suffix(".parquet.part")

    try:
        merged.to_parquet(
            temporary,
            compression="zstd",
            index=False,
        )
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)

    status_counts = merged["weather_status"].value_counts()

    result = {
        "month": period,
        "flights": original_count,
        "weather_matched": int(matched.sum()),
        "match_rate_pct": round(
            100 * matched.mean(), 4
        ),
        "airport_weather_unavailable": int(
            status_counts.get(
                "airport_weather_unavailable", 0
            )
        ),
        "invalid_or_ambiguous_departure_time": int(
            status_counts.get(
                "invalid_or_ambiguous_departure_time", 0
            )
        ),
        "hour_not_found": int(
            status_counts.get("hour_not_found", 0)
        ),
    }

    print(
        f"  Flights: {original_count:,} | "
        f"Weather matched: {matched.sum():,} | "
        f"Rate: {result['match_rate_pct']:.2f}%"
    )

    return result


def main():
    """Process all monthly flights and report weather coverage.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/merge_flight_weather.py"""
    catalog = pd.read_csv(CATALOG_PATH)

    catalog = catalog.loc[
        catalog["status"].eq("matched")
    ]

    timezones = dict(
        zip(catalog["origin"], catalog["timezone"])
    )

    files = sorted(MONTHLY_DIR.glob("*.parquet"))

    if len(files) != 21:
        raise ValueError(
            f"Expected 21 monthly files; found {len(files)}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = []

    for path in files:
        results.append(
            merge_month(path, timezones)
        )

    summary = pd.DataFrame(results)

    summary.to_csv(
        OUTPUT_DIR / "merge_summary.csv",
        index=False,
    )

    total = int(summary["flights"].sum())
    matched = int(summary["weather_matched"].sum())

    if total != 12_300_617:
        raise AssertionError(
            f"Unexpected nationwide flight count: {total:,}"
        )

    print("\n" + "=" * 55)
    print("NATIONWIDE WEATHER MERGE SUMMARY")
    print("=" * 55)
    print(f"Monthly files: {len(summary)}")
    print(f"Total flights retained: {total:,}")
    print(f"Weather matched: {matched:,}")
    print(f"Match rate: {100 * matched / total:.2f}%")

    for column in [
        "airport_weather_unavailable",
        "invalid_or_ambiguous_departure_time",
        "hour_not_found",
    ]:
        print(
            f"{column}: "
            f"{summary[column].sum():,}"
        )

    print(
        f"\nSaved results to: {OUTPUT_DIR}"
    )


if __name__ == "__main__":
    main()
