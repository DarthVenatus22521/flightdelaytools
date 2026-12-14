
"""Download historical hourly weather for DFW, DEN, and SLC."""

from pathlib import Path

import pandas as pd
import requests

OUTPUT_DIR = Path("data/weather")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

AIRPORTS = {
    "DFW": (32.8998, -97.0403),
    "DEN": (39.8561, -104.6737),
    "SLC": (40.7899, -111.9791),
}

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

API_URL = "https://archive-api.open-meteo.com/v1/archive"


def download_airport_weather(airport, latitude, longitude):
    """Retrieve hourly historical weather for one airport.
    
    Parameters
    ----------
    airport : str
        Three-letter airport code whose weather is requested or validated.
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
    >>> hourly_weather = download_airport_weather("DEN", 39.8561, -104.6737)"""

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "start_date": "2025-01-01",
        "end_date": "2026-10-01",
        "hourly": ",".join(VARIABLES),
        "timezone": "UTC",
    }

    response = requests.get(
        API_URL,
        params=params,
        timeout=180,
    )
    response.raise_for_status()

    data = response.json()

    if "hourly" not in data:
        raise ValueError(
            f"No hourly weather returned for {airport}"
        )

    weather = pd.DataFrame(data["hourly"])

    weather = weather.rename(
        columns={"time": "weather_time_utc"}
    )

    weather["weather_time_utc"] = pd.to_datetime(
        weather["weather_time_utc"],
        utc=True,
    )

    weather["origin"] = airport

    return weather


def main():
    """Run the script’s command-line workflow.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/three_airport/download_weather.py"""
    all_weather = []

    for airport, (latitude, longitude) in AIRPORTS.items():
        print(f"Downloading weather for {airport}...")

        weather = download_airport_weather(
            airport,
            latitude,
            longitude,
        )

        path = OUTPUT_DIR / f"{airport}_weather.parquet"

        weather.to_parquet(path, index=False)

        print(
            f"  Saved {len(weather):,} hourly records"
        )
        print(f"  File: {path}")

        all_weather.append(weather)

    combined = pd.concat(
        all_weather,
        ignore_index=True,
    )

    combined = combined.sort_values(
        ["origin", "weather_time_utc"]
    )

    combined.to_parquet(
        OUTPUT_DIR / "all_airport_weather.parquet",
        index=False,
    )

    print("\nWEATHER DOWNLOAD COMPLETE")
    print(f"Total hourly records: {len(combined):,}")
    print(
        "Date range:",
        combined["weather_time_utc"].min(),
        "to",
        combined["weather_time_utc"].max(),
    )

    print("\nMissing values:")
    print(combined.isna().sum().to_string())


if __name__ == "__main__":
    main()
