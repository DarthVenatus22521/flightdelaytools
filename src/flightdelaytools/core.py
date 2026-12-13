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
    """Read one BTS flight-data CSV without modifying its columns.
    
    Parameters
    ----------
    path : str or pathlib.Path
        Path to the CSV file to load.
    
    Returns
    -------
    pandas.DataFrame
        Raw BTS records; pass the result to ``clean_flight_data`` before analysis.
    
    Examples
    --------
    >>> raw = load_flight_data("data/airport_data_combined.csv")
    >>> cleaned = clean_flight_data(raw)
    """
    return pd.read_csv(path, low_memory=False)


def clean_flight_data(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize BTS flight data and derive arrival-delay indicators.
    
    A flight is eligible for the arrival-delay calculation only when it was
    not cancelled, not diverted, and has a recorded arrival delay. An
    eligible arrival delayed by at least 15 minutes is considered delayed;
    negative arrival delays (early arrivals) are retained.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Raw BTS-style flight records containing flight date, reporting
        airline, origin, destination, arrival delay, cancellation flag,
        and diversion flag. Scheduled departure time and delay-cause columns
        are optional.
    
    Returns
    -------
    pandas.DataFrame
        Copy with standardized identifiers and types plus ``flight_date``,
        ``eligible_arrival``, ``arrival_delayed_15``, ``day_of_week``,
        ``month``, and, when scheduled time is supplied, ``departure_hour``.
    
    Raises
    ------
    ValueError
        If required columns are absent or two input columns normalize to
        the same name.
    
    Examples
    --------
    >>> raw = load_flight_data("data/airport_data_combined.csv")
    >>> flights = clean_flight_data(raw)
    >>> flights[["origin", "eligible_arrival", "arrival_delayed_15"]].head()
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
    """Select cleaned flights by carrier, origin airport, or date range.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Records returned by ``clean_flight_data``.
    airlines : str or iterable of str, optional
        Reporting-airline code(s) to include; default ``None`` includes all.
    origins : str or iterable of str, optional
        Departure-airport code(s) to include; default ``None`` includes all.
    start : str or datetime-like, optional
        Inclusive earliest flight date; default ``None`` has no lower bound.
    end : str or datetime-like, optional
        Inclusive latest flight date; default ``None`` has no upper bound.
    
    Returns
    -------
    pandas.DataFrame
        Independent copy containing only records satisfying all filters.
    
    Examples
    --------
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> den_2025 = filter_flights(flights, origins="DEN", start="2025-01-01", end="2025-12-31")
    """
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
    """Summarize arrival-delay and cancellation rates for chosen groups.
    
    Only eligible arrivals enter the arrival-delay-rate denominator;
    cancellation rates use all flights in each group. Rates are percentages.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Cleaned records with arrival eligibility and delay indicators.
    by : str or list of str, default "origin"
        One or more column names used to group flights.
    
    Returns
    -------
    pandas.DataFrame
        Group columns plus ``flights``, ``eligible_arrivals``,
        ``delayed_arrivals``, ``cancelled_flights``,
        ``average_arrival_delay_minutes``, ``delay_rate_pct``, and
        ``cancellation_rate_pct``. Groups without eligible arrivals have
        an undefined (NaN) arrival delay rate.
    
    Raises
    ------
    ValueError
        If ``by`` specifies no group columns.
    
    Examples
    --------
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> rates = calculate_delay_rates(flights, by=["origin", "airline"])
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
    """Rank reporting airlines by eligible arrival-delay rate.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Records returned by ``clean_flight_data``.
    
    Returns
    -------
    pandas.DataFrame
        Carrier-level summary from ``calculate_delay_rates`` sorted by
        ``delay_rate_pct`` in descending order. Airlines are *reporting*
        carriers rather than necessarily the marketed brands.
    
    Examples
    --------
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> airline_summary = compare_airlines(flights)
    """
    return calculate_delay_rates(df, "airline").sort_values("delay_rate_pct", ascending=False)


def compare_airports(df: pd.DataFrame) -> pd.DataFrame:
    """Rank departure airports by eligible arrival-delay rate.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Records returned by ``clean_flight_data``.
    
    Returns
    -------
    pandas.DataFrame
        Origin-airport summary from ``calculate_delay_rates`` sorted by
        ``delay_rate_pct`` in descending order.
    
    Examples
    --------
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> airport_summary = compare_airports(flights)
    """
    return calculate_delay_rates(df, "origin").sort_values("delay_rate_pct", ascending=False)


def summarize_delay_causes(df: pd.DataFrame) -> pd.DataFrame:
    """Sum BTS-reported delay-cause minutes for eligible arrivals.
    
    Missing cause-minute values are not interpreted as confirmed zeros.
    These are descriptive reported totals, not flight-level causal findings.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Cleaned flights with ``eligible_arrival`` and at least one BTS
        delay-cause column (carrier, weather, NAS, security, or late aircraft).
    
    Returns
    -------
    pandas.DataFrame
        ``cause`` and ``reported_minutes`` columns ordered by decreasing
        reported minutes; missing totals remain NaN when appropriate.
    
    Raises
    ------
    ValueError
        If no recognized delay-cause columns are present.
    
    Examples
    --------
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> cause_totals = summarize_delay_causes(flights)
    """
    present = [c for c in DELAY_CAUSES if c in df]
    if not present:
        raise ValueError("No BTS delay-cause columns found")
    subset = df.loc[df["eligible_arrival"], present]
    return (pd.DataFrame({"cause": present, "reported_minutes": [subset[c].sum(min_count=1) for c in present]})
            .sort_values("reported_minutes", ascending=False).reset_index(drop=True))
