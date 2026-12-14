
"""Build a nationwide BTS airport catalog.

Matches BTS departure codes to airport coordinates and
IANA time zones using the airportsdata reference package.

Run:
    uv run python examples/build_airport_catalog.py
"""

from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import airportsdata
import pandas as pd


MONTHLY_DIR = Path("data/nationwide/monthly")
OUTPUT_DIR = Path("data/nationwide")

CATALOG_PATH = OUTPUT_DIR / "airport_catalog.csv"
UNMATCHED_PATH = OUTPUT_DIR / "unmatched_airports.csv"

EXPECTED_MONTHS = 21

# United States and relevant U.S. territories.
US_COUNTRIES = {
    "US", "PR", "GU", "VI", "AS", "MP", "UM"
}


def collect_airports():
    """Count departure airports across all monthly BTS files.
    
    Returns
    -------
    collections.Counter
        Departure-airport flight counts across the monthly BTS files.
    
    Examples
    --------
    >>> counts = collect_airports()"""
    files = sorted(MONTHLY_DIR.glob("*.parquet"))

    if len(files) != EXPECTED_MONTHS:
        raise ValueError(
            f"Expected {EXPECTED_MONTHS} monthly files; "
            f"found {len(files)}."
        )

    counts = Counter()

    for path in files:
        data = pd.read_parquet(
            path,
            columns=["Origin"],
        )

        values = (
            data["Origin"]
            .dropna()
            .astype(str)
            .str.strip()
            .str.upper()
        )

        counts.update(values.value_counts().to_dict())

    return counts


def build_catalog():
    """Match BTS airport codes to coordinates and time zones.
    
    Returns
    -------
    pandas.DataFrame
        Airport metadata, coordinates, time zones, and flight volumes.
    
    Examples
    --------
    >>> catalog = build_catalog()"""
    counts = collect_airports()

    by_iata = airportsdata.load("IATA")
    by_lid = airportsdata.load("LID")

    records = []

    for code, flights in sorted(counts.items()):
        # Prefer IATA codes, which BTS commonly uses.
        airport = by_iata.get(code)
        source = "IATA" if airport else None

        if airport is None:
            airport = by_lid.get(code)
            source = "FAA LID" if airport else None

        if airport is None:
            records.append({
                "origin": code,
                "flights": flights,
                "name": None,
                "city": None,
                "country": None,
                "latitude": None,
                "longitude": None,
                "timezone": None,
                "match_source": None,
                "status": "unmatched",
            })
            continue

        latitude = airport.get("lat")
        longitude = airport.get("lon")
        timezone = airport.get("tz")
        country = airport.get("country")

        valid_timezone = False

        if timezone:
            try:
                ZoneInfo(timezone)
                valid_timezone = True
            except (ZoneInfoNotFoundError, ValueError):
                pass

        valid_location = (
            latitude is not None
            and longitude is not None
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        )

        if country not in US_COUNTRIES:
            status = "review_country"
        elif not valid_location:
            status = "missing_coordinates"
        elif not valid_timezone:
            status = "missing_timezone"
        else:
            status = "matched"

        records.append({
            "origin": code,
            "flights": flights,
            "name": airport.get("name"),
            "city": airport.get("city"),
            "country": country,
            "latitude": latitude,
            "longitude": longitude,
            "timezone": timezone,
            "match_source": source,
            "status": status,
        })

    catalog = pd.DataFrame(records)

    # Historical airport-code compatibility.
    #
    # PBI appears in BTS records for 2025–2026 but
    # may not resolve in newer airport reference data
    # following the airport's identifier changes.
    #
    # Coordinates: Florida DOT airport directory.
    # Time zone: Eastern Time (West Palm Beach, FL).
    historical_overrides = {
        "PBI": {
            "name": "Palm Beach International Airport",
            "city": "West Palm Beach",
            "country": "US",
            "latitude": 26.683167,
            "longitude": -80.095600,
            "timezone": "America/New_York",
            "match_source": "Historical FAA/FDOT reference",
            "status": "matched",
        }
    }

    for code, metadata in historical_overrides.items():
        mask = (
            catalog["origin"].eq(code)
            & catalog["status"].ne("matched")
        )

        if mask.any():
            for column, value in metadata.items():
                catalog.loc[mask, column] = value

    return catalog.sort_values(
        "flights",
        ascending=False,
    ).reset_index(drop=True)


def main():
    """Save and validate the nationwide airport catalog.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/build_airport_catalog.py"""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    catalog = build_catalog()

    catalog.to_csv(
        CATALOG_PATH,
        index=False,
    )

    unmatched = catalog.loc[
        catalog["status"].ne("matched")
    ].copy()

    unmatched.to_csv(
        UNMATCHED_PATH,
        index=False,
    )

    total_flights = int(catalog["flights"].sum())
    matched = catalog["status"].eq("matched")
    matched_flights = int(
        catalog.loc[matched, "flights"].sum()
    )

    print("\n" + "=" * 55)
    print("NATIONWIDE AIRPORT CATALOG VALIDATION")
    print("=" * 55)

    print(f"Unique airports: {len(catalog):,}")
    print(f"Total flights: {total_flights:,}")
    print(f"Matched airports: {matched.sum():,}")
    print(f"Airports requiring review: {(~matched).sum():,}")

    print(
        "Flight coverage from matched airports: "
        f"{100 * matched_flights / total_flights:.2f}%"
    )

    print("\nMatching status:")
    print(
        catalog["status"]
        .value_counts()
        .to_string()
    )

    print("\nTop 10 airports:")
    print(
        catalog[
            ["origin", "name", "flights", "timezone", "status"]
        ].head(10).to_string(index=False)
    )

    if not unmatched.empty:
        print("\nAirports requiring review:")
        print(
            unmatched[
                ["origin", "flights", "country", "status"]
            ].to_string(index=False)
        )

    print(f"\nCatalog saved: {CATALOG_PATH}")
    print(f"Review report: {UNMATCHED_PATH}")


if __name__ == "__main__":
    main()
