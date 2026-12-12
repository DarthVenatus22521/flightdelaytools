"""Import, clean, and summarize BTS Reporting Carrier On-Time Performance data."""
from pathlib import Path
import pandas as pd

REQUIRED = {"flight_date", "airline", "origin", "dest", "arr_delay", "cancelled", "diverted"}
OPTIONAL_NUMERIC = ("dep_delay", "crs_dep_time", "carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay")
DELAY_CAUSES = ("carrier_delay", "weather_delay", "nas_delay", "security_delay", "late_aircraft_delay")
ALIASES = {
    "flightdate": "flight_date", "fl_date": "flight_date", "flight_date": "flight_date",
    "reporting_airline": "airline", "op_unique_carrier": "airline", "uniquecarrier": "airline", "unique_carrier": "airline", "airline": "airline",
    "origin": "origin", "dest": "dest", "destination": "dest",
    "arrdelay": "arr_delay", "arr_delay": "arr_delay", "depdelay": "dep_delay", "dep_delay": "dep_delay",
    "cancelled": "cancelled", "diverted": "diverted", "crsdeptime": "crs_dep_time", "crs_dep_time": "crs_dep_time",
    "carrierdelay": "carrier_delay", "carrier_delay": "carrier_delay", "weatherdelay": "weather_delay", "weather_delay": "weather_delay",
    "nasdelay": "nas_delay", "nas_delay": "nas_delay", "securitydelay": "security_delay", "security_delay": "security_delay",
    "lateaircraftdelay": "late_aircraft_delay", "late_aircraft_delay": "late_aircraft_delay",
}


def load_flight_data(path: str | Path) -> pd.DataFrame:
    """Read one BTS CSV file; call clean_flight_data on the result."""
    return pd.read_csv(path, low_memory=False)


def clean_flight_data(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize BTS columns and create valid arrival-delay indicators.

    A flight is arrival-delay-eligible if not cancelled/diverted and ARR_DELAY is present.
    15+ minutes late is delayed. Early arrivals retain negative ARR_DELAY.
    """
    data = df.copy()
    data.columns = [str(c).strip().lower().replace(" ", "_") for c in data.columns]
    data = data.rename(columns={c: ALIASES.get(c, c) for c in data.columns})

    if data.columns.duplicated().any():
        duplicates = data.columns[data.columns.duplicated()].tolist()
        raise ValueError(f"Duplicate columns after normalization: {duplicates}")
    missing = REQUIRED.difference(data.columns)
    if missing:
        raise ValueError(f"Missing required BTS columns: {sorted(missing)}")
    data["flight_date"] = pd.to_datetime(
        data["flight_date"],
        format="mixed",
        errors="coerce"
    )
    for col in ("arr_delay", "cancelled", "diverted", *OPTIONAL_NUMERIC):
        if col in data:
            data[col] = pd.to_numeric(data[col], errors="coerce")
    for col in ("airline", "origin", "dest"):
        data[col] = data[col].astype("string").str.strip().str.upper()
    data["eligible_arrival"] = data["cancelled"].eq(0) & data["diverted"].eq(0) & data["arr_delay"].notna()
    data["arrival_delayed_15"] = data["eligible_arrival"] & data["arr_delay"].ge(15)
    data["day_of_week"] = data["flight_date"].dt.day_name()
    data["month"] = data["flight_date"].dt.to_period("M").astype("string")
    if "crs_dep_time" in data:
        # BTS HHMM: 5 -> midnight hour; 1345 -> 13; 2400 -> 0.
        hours = (data["crs_dep_time"] // 100).where(data["crs_dep_time"].notna())
        data["departure_hour"] = hours.mod(24).astype("Int64")
    return data


def filter_flights(df: pd.DataFrame, *, airlines=None, origins=None, start=None, end=None) -> pd.DataFrame:
    """Filter cleaned records; airport selection is by departure airport."""
    result = df.copy()
    if airlines is not None:
        result = result[result["airline"].isin([airlines] if isinstance(airlines, str) else airlines)]
    if origins is not None:
        result = result[result["origin"].isin([origins] if isinstance(origins, str) else origins)]
    if start is not None:
        result = result[result["flight_date"] >= pd.Timestamp(start)]
    if end is not None:
        result = result[result["flight_date"] <= pd.Timestamp(end)]
    return result.copy()


def calculate_delay_rates(df: pd.DataFrame, by: str | list[str] = "origin") -> pd.DataFrame:
    """Return eligible counts, late-arrival counts and rate (%) for each group.

    Cancelled/diverted flights are excluded from the delay-rate denominator.
    The cancellation rate uses all rows in the group as its denominator.
    """
    groups = [by] if isinstance(by, str) else list(by)
    if not groups:
        raise ValueError("Specify at least one grouping column")
    result = (df.groupby(groups, dropna=False).agg(
        flights=("flight_date", "size"),
        eligible_arrivals=("eligible_arrival", "sum"),
        delayed_arrivals=("arrival_delayed_15", "sum"),
        cancelled_flights=("cancelled", lambda x: x.eq(1).sum()),
        average_arrival_delay_minutes=("arr_delay", lambda x: x[df.loc[x.index, "eligible_arrival"]].mean()),
    ).reset_index())
    result["delay_rate_pct"] = (100 * result["delayed_arrivals"] / result["eligible_arrivals"].replace(0, float("nan")))
    result["cancellation_rate_pct"] = 100 * result["cancelled_flights"] / result["flights"]
    return result


def compare_airlines(df: pd.DataFrame) -> pd.DataFrame:
    """Compare reporting carriers (not marketing airlines)."""
    return calculate_delay_rates(df, "airline").sort_values("delay_rate_pct", ascending=False)


def compare_airports(df: pd.DataFrame) -> pd.DataFrame:
    """Compare flights departing each origin airport."""
    return calculate_delay_rates(df, "origin").sort_values("delay_rate_pct", ascending=False)


def summarize_delay_causes(df: pd.DataFrame) -> pd.DataFrame:
    """Sum reported delay-cause minutes across eligible arrivals.

    BTS may leave cause minutes blank for flights below its reporting threshold;
    these are *not* treated as identified zero causes. These are descriptive
    totals, not proof that any single factor caused a specific flight delay.
    """
    present = [c for c in DELAY_CAUSES if c in df]
    if not present:
        raise ValueError("No BTS delay-cause columns found")
    subset = df.loc[df["eligible_arrival"], present]
    return (pd.DataFrame({"cause": present, "reported_minutes": [subset[c].sum(min_count=1) for c in present]})
            .sort_values("reported_minutes", ascending=False).reset_index(drop=True))
