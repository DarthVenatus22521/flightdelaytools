
"""Generate synthetic flight and weather demonstration data.

Run:
    uv run python examples/generate_demo_data.py

All generated records are artificial.
"""

from pathlib import Path

import numpy as np
import pandas as pd


OUTPUT = Path("examples/data/demo_flight_weather.parquet")
SEED = 386
N = 24_000


def generate_demo_data(n=N, seed=SEED):
    """Generate artificial BTS-compatible flight/weather records.
    
    Parameters
    ----------
    n : int, optional
        Number of synthetic flight records to generate. Default is ``N``.
    seed : int, optional
        Random seed for reproducible synthetic observations. Default is ``SEED``.
    
    Returns
    -------
    pandas.DataFrame
        Reproducible synthetic flight records containing compatible BTS and weather fields.
    
    Examples
    --------
    >>> demo = generate_demo_data(n=100, seed=386)"""
    rng = np.random.default_rng(seed)

    dates = pd.to_datetime(
        rng.choice(
            pd.date_range("2025-01-01", "2026-09-30"),
            size=n,
        )
    )

    origins = rng.choice(
        ["DFW", "DEN", "SLC"],
        size=n,
        p=[0.42, 0.42, 0.16],
    )

    airlines = rng.choice(
        ["AA", "DL", "UA", "WN", "OO", "F9"],
        size=n,
    )

    destinations = rng.choice(
        ["ATL", "LAX", "ORD", "JFK", "SEA", "PHX"],
        size=n,
    )

    hours = rng.integers(5, 24, size=n)
    minutes = rng.choice([0, 15, 30, 45], size=n)

    crs_dep_time = hours * 100 + minutes

    # Artificial weather conditions.
    precipitation = rng.choice(
        [0.0, 0.2, 1.0, 4.0, 10.0],
        size=n,
        p=[0.70, 0.12, 0.10, 0.06, 0.02],
    )

    temperature = rng.normal(16, 12, size=n)
    wind = rng.gamma(shape=2.5, scale=5, size=n)
    snow = np.where(
        temperature < 2,
        precipitation * rng.uniform(0.0, 1.5, size=n),
        0.0,
    )

    # Delays are simulated to illustrate relationships.
    risk = (
        0.15
        + 0.07 * (origins == "DFW")
        + 0.04 * (origins == "DEN")
        + 0.09 * (precipitation > 0)
        + 0.07 * (wind >= 30)
        + 0.05 * (hours >= 20)
    )

    delayed = rng.random(n) < np.clip(risk, 0, 0.85)

    cancellations = (
        rng.random(n)
        < np.clip(
            0.012 + 0.025 * (precipitation >= 4),
            0, 0.25,
        )
    )

    diversions = (rng.random(n) < 0.004) & ~cancellations

    arr_delay = np.where(
        delayed,
        rng.integers(15, 151, size=n),
        rng.integers(-25, 15, size=n),
    ).astype(float)

    arr_delay[cancellations | diversions] = np.nan

    cancellation_codes = np.full(n, None, dtype=object)
    cancellation_codes[cancellations] = rng.choice(
        ["A", "B", "C"],
        size=int(cancellations.sum()),
        p=[0.45, 0.35, 0.20],
    )

    weather_codes = np.where(
        snow > 0,
        71,
        np.where(precipitation > 0, 61, 0),
    )

    df = pd.DataFrame({
        "FlightDate": pd.DatetimeIndex(dates).strftime("%Y-%m-%d"),
        "Reporting_Airline": airlines,
        "Origin": origins,
        "Dest": destinations,
        "CRSDepTime": crs_dep_time,
        "ArrDelay": arr_delay,
        "Cancelled": cancellations.astype(int),
        "Diverted": diversions.astype(int),
        "CancellationCode": cancellation_codes,
        "temperature_2m": temperature.round(2),
        "relative_humidity_2m": rng.integers(25, 100, n),
        "precipitation": precipitation,
        "rain": np.where(temperature >= 2, precipitation, 0),
        "snowfall": snow.round(2),
        "wind_speed_10m": wind.round(2),
        "wind_gusts_10m": (
            wind + rng.uniform(0, 18, n)
        ).round(2),
        "weather_code": weather_codes,
        "is_precipitating": precipitation > 0,
        "is_snowing": snow > 0,
        "is_windy": wind >= 30,
    })

    return df.sort_values(
        ["FlightDate", "Origin"]
    ).reset_index(drop=True)


def main():
    """Run the script’s command-line workflow.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/generate_demo_data.py"""
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    data = generate_demo_data()
    data.to_parquet(OUTPUT, index=False)

    print(f"Saved {len(data):,} synthetic flights")
    print(f"Output: {OUTPUT}")
    print(f"File size: {OUTPUT.stat().st_size / 1024:.1f} KB")
    print("WARNING: All data are synthetic.")


if __name__ == "__main__":
    main()
