
"""Merge BTS flight records with hourly airport weather.

Run:
    uv run python examples/merge_flight_weather.py
"""

from pathlib import Path

import pandas as pd


FLIGHT_PATH = Path("data/airport_data_combined.csv")
WEATHER_PATH = Path(
    "data/weather/all_airport_weather.parquet"
)
OUTPUT_PATH = Path(
    "data/processed/flight_weather_merged.parquet"
)

AIRPORT_TIMEZONES = {
    "DFW": "America/Chicago",
    "DEN": "America/Denver",
    "SLC": "America/Denver",
}


def create_departure_timestamps(flights):
    """Convert scheduled local departure times to UTC.
    
    Parameters
    ----------
    flights : pandas.DataFrame
        BTS flight observations, including dates, times, and origin codes.
    
    Returns
    -------
    pandas.DataFrame
        Flight records with airport-local scheduled departures converted to UTC.
    
    Examples
    --------
    >>> flights_with_utc = create_departure_timestamps(flights)"""
    data = flights.copy()

    required = {"FlightDate", "CRSDepTime", "Origin"}
    missing = required - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing BTS columns: {sorted(missing)}"
        )

    data["flight_date"] = pd.to_datetime(
        data["FlightDate"],
        format="mixed",
        errors="coerce",
    )

    # CRSDepTime is HHMM, e.g. 530 = 05:30.
    times = pd.to_numeric(
        data["CRSDepTime"], errors="coerce"
    )

    hours = times // 100
    minutes = times % 100

    valid = (
        data["flight_date"].notna()
        & times.notna()
        & (times >= 0)
        & (times <= 2400)
        & minutes.between(0, 59)
        & (
            hours.between(0, 23)
            | (times == 2400)
        )
    )

    # Treat a 2400 departure as midnight next day.
    data["scheduled_local"] = pd.NaT

    data.loc[valid, "scheduled_local"] = (
        data.loc[valid, "flight_date"]
        + pd.to_timedelta(
            hours.loc[valid], unit="h"
        )
        + pd.to_timedelta(
            minutes.loc[valid], unit="m"
        )
    )

    data["scheduled_departure_utc"] = pd.NaT

    # Build UTC-aware timestamps separately for
    # each airport's local timezone.
    parts = []

    for airport, timezone in AIRPORT_TIMEZONES.items():
        subset = data.loc[
            data["Origin"].eq(airport)
        ].copy()

        local_times = pd.to_datetime(
            subset["scheduled_local"],
            errors="coerce",
        )

        # Ambiguous fall DST times are marked missing;
        # spring-forward nonexistent times are also
        # marked missing rather than guessed.
        localized = local_times.dt.tz_localize(
            timezone,
            ambiguous="NaT",
            nonexistent="NaT",
        )

        subset["scheduled_departure_utc"] = (
            localized.dt.tz_convert("UTC")
        )

        parts.append(subset)

    data = pd.concat(parts, ignore_index=True)

    data["weather_time_utc"] = (
        pd.to_datetime(
            data["scheduled_departure_utc"],
            utc=True,
        ).dt.floor("h")
    )

    return data


def merge_flight_weather():
    """Build a custom BTS + historical weather dataset.
    
    Returns
    -------
    pandas.DataFrame
        Flight records merged with historical airport weather.
    
    Examples
    --------
    >>> merged = merge_flight_weather()"""
    print("Loading BTS flight data...")

    flights = pd.read_csv(
        FLIGHT_PATH,
        low_memory=False,
    )

    print(f"Flights loaded: {len(flights):,}")

    flights = create_departure_timestamps(flights)

    print("Loading historical weather...")

    weather = pd.read_parquet(WEATHER_PATH)

    weather["weather_time_utc"] = pd.to_datetime(
        weather["weather_time_utc"],
        utc=True,
    )

    weather = weather.rename(
        columns={"origin": "Origin"}
    )

    keys = ["Origin", "weather_time_utc"]

    if weather.duplicated(keys).any():
        raise ValueError(
            "Weather contains duplicate airport/hour keys"
        )

    print("Merging flight and weather records...")

    merged = flights.merge(
        weather,
        on=keys,
        how="left",
        validate="many_to_one",
        indicator=True,
    )

    if len(merged) != len(flights):
        raise AssertionError(
            "Merge unexpectedly changed flight count"
        )

    matched = merged["_merge"].eq("both")
    match_rate = matched.mean() * 100

    print("\nMERGE VALIDATION")
    print("-" * 50)
    print(f"Flight records: {len(merged):,}")
    print(f"Matched weather: {matched.sum():,}")
    print(f"Unmatched weather: {(~matched).sum():,}")
    print(f"Match rate: {match_rate:.2f}%")

    print("\nMissing scheduled UTC timestamps:")
    print(
        merged["scheduled_departure_utc"]
        .isna()
        .sum()
    )

    print("\nWeather match rates by airport:")
    print(
        merged.assign(weather_matched=matched)
        .groupby("Origin")["weather_matched"]
        .agg(["count", "sum", "mean"])
        .to_string()
    )

    # Simple weather features for descriptive analysis.
    merged["is_precipitating"] = (
        merged["precipitation"] > 0
    ).where(merged["precipitation"].notna())

    merged["is_snowing"] = (
        merged["snowfall"] > 0
    ).where(merged["snowfall"].notna())

    merged["is_windy"] = (
        merged["wind_speed_10m"] >= 30
    ).where(merged["wind_speed_10m"].notna())

    merged = merged.drop(
        columns=["_merge"]
    )

    OUTPUT_PATH.parent.mkdir(
        parents=True, exist_ok=True
    )

    # Retain the original BTS FlightDate column.
    # The package will normalize it when loading the data.
    if "FlightDate" in merged.columns:
        merged = merged.drop(columns=["flight_date"])

    merged.to_parquet(
        OUTPUT_PATH,
        index=False,
    )

    print(f"\nSaved custom dataset: {OUTPUT_PATH}")

    return merged


if __name__ == "__main__":
    merge_flight_weather()
