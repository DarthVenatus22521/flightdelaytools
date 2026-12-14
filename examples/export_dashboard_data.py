"""Export compact, real nationwide flight summaries for Streamlit.

Run from repository root:
    uv run python examples/export_dashboard_data.py

Inputs stay local under data/nationwide/processed/. Outputs are small
Parquet summary tables suitable for version control and deployment.
"""

from pathlib import Path
import pandas as pd
import pyarrow.parquet as pq

SOURCE_DIR = Path('data/nationwide/processed')
OUTPUT_DIR = Path('examples/data')

REQUIRED = [
    'Origin', 'Reporting_Airline', 'CRSDepTime', 'ArrDelay',
    'Cancelled', 'Diverted', 'weather_matched',
    'temperature_2m', 'precipitation', 'wind_speed_10m',
]


def summarize_month(path):
    """Return airline, hourly, and weather summaries for one month.

    Parameters
    ----------
    path : pathlib.Path
        A merged nationwide monthly Parquet file.

    Returns
    -------
    tuple[pandas.DataFrame, pandas.DataFrame, pandas.DataFrame]
        Airport-airline, airport-hour, and airport-weather summaries.

    Examples
    --------
    >>> from pathlib import Path
    >>> # summarize_month(Path('data/nationwide/processed/2025_01.parquet'))
    """
    columns = set(pq.read_schema(path).names)
    missing = set(REQUIRED) - columns
    if missing:
        raise ValueError(f'{path.name} missing required columns: {sorted(missing)}')

    df = pd.read_parquet(path, columns=REQUIRED)
    df['month'] = path.stem.replace('_', '-')
    df['Origin'] = df['Origin'].astype('string').fillna('UNKNOWN')
    df['Reporting_Airline'] = df['Reporting_Airline'].astype('string').fillna('UNKNOWN')

    cancelled = pd.to_numeric(df['Cancelled'], errors='coerce').eq(1)
    diverted = pd.to_numeric(df['Diverted'], errors='coerce').eq(1)
    arrival_delay = pd.to_numeric(df['ArrDelay'], errors='coerce')
    eligible = ~cancelled & ~diverted & arrival_delay.notna()
    delayed = eligible & arrival_delay.ge(15)
    matched = df['weather_matched'].fillna(False).astype(bool)
    precipitation = pd.to_numeric(df['precipitation'], errors='coerce')
    temperature = pd.to_numeric(df['temperature_2m'], errors='coerce')
    wind = pd.to_numeric(df['wind_speed_10m'], errors='coerce')

    df['flights'] = 1
    df['cancelled_flights'] = cancelled.astype('int32')
    df['diverted_flights'] = diverted.astype('int32')
    df['eligible_arrivals'] = eligible.astype('int32')
    df['delayed_arrivals'] = delayed.astype('int32')
    df['weather_matched_flights'] = matched.astype('int32')
    df['arrival_delay_minutes_sum'] = arrival_delay.where(eligible, 0).fillna(0)

    metrics = [
        'flights', 'cancelled_flights', 'diverted_flights',
        'eligible_arrivals', 'delayed_arrivals',
        'weather_matched_flights', 'arrival_delay_minutes_sum',
    ]

    airline = (
        df.groupby(['month', 'Origin', 'Reporting_Airline'], observed=True, dropna=False)[metrics]
        .sum().reset_index()
    )

    # CRSDepTime uses HHMM. 2400 is midnight; invalid times stay unknown.
    hhmm = pd.to_numeric(df['CRSDepTime'], errors='coerce')
    hour = hhmm.floordiv(100)
    minute = hhmm.mod(100)
    valid = hhmm.between(0, 2400) & minute.between(0, 59) & (hour.between(0, 23) | hhmm.eq(2400))
    df['departure_hour'] = hour.where(valid).replace(24, 0).astype('Int64')
    hourly = (
        df.groupby(['month', 'Origin', 'departure_hour'], observed=True, dropna=False)[metrics]
        .sum().reset_index()
    )

    # Only genuine, matched weather measurements appear in weather summaries.
    wet = precipitation.gt(0)
    condition = pd.Series('Unknown', index=df.index, dtype='string')
    condition.loc[matched & precipitation.notna() & ~wet] = 'Dry'
    condition.loc[matched & precipitation.notna() & wet] = 'Precipitation'
    df['weather_condition'] = condition
    df['temp_sum'] = temperature.where(matched, 0).fillna(0)
    df['temp_observations'] = (matched & temperature.notna()).astype('int32')
    df['wind_sum'] = wind.where(matched, 0).fillna(0)
    df['wind_observations'] = (matched & wind.notna()).astype('int32')
    df['precipitation_sum'] = precipitation.where(matched, 0).fillna(0)
    df['precipitation_observations'] = (matched & precipitation.notna()).astype('int32')

    weather_metrics = metrics + [
        'temp_sum', 'temp_observations', 'wind_sum', 'wind_observations',
        'precipitation_sum', 'precipitation_observations',
    ]
    weather = (
        df.groupby(['month', 'Origin', 'weather_condition'], observed=True, dropna=False)[weather_metrics]
        .sum().reset_index()
    )
    return airline, hourly, weather


def main():
    """Validate 21 monthly files and write compact dashboard datasets.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/export_dashboard_data.py"""
    files = sorted(SOURCE_DIR.glob('20??_??.parquet'))
    expected = {f'{year}_{month:02d}' for year, months in ((2025, range(1, 13)), (2026, range(1, 10))) for month in months}
    if {p.stem for p in files} != expected or len(files) != 21:
        raise ValueError('Expected exactly 21 monthly merged files, January 2025–September 2026.')

    airline_parts, hourly_parts, weather_parts = [], [], []
    for path in files:
        airline, hourly, weather = summarize_month(path)
        airline_parts.append(airline)
        hourly_parts.append(hourly)
        weather_parts.append(weather)
        print(f'{path.stem}: {int(airline["flights"].sum()):,} flights')

    tables = {
        'nationwide_airport_airline_month.parquet': pd.concat(airline_parts, ignore_index=True),
        'nationwide_airport_hour_month.parquet': pd.concat(hourly_parts, ignore_index=True),
        'nationwide_airport_weather_month.parquet': pd.concat(weather_parts, ignore_index=True),
    }
    expected_flights = 12_300_617
    for name, data in tables.items():
        total = int(data['flights'].sum())
        if total != expected_flights:
            raise AssertionError(f'{name}: {total:,} flights, expected {expected_flights:,}')

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, data in tables.items():
        destination = OUTPUT_DIR / name
        data.to_parquet(destination, index=False, compression='zstd')
        print(f'Saved {destination}: {len(data):,} summary rows, {destination.stat().st_size / (1024 ** 2):.2f} MiB')

    weather = tables['nationwide_airport_weather_month.parquet']
    print('\nVALIDATION')
    print(f'Total flight records: {int(weather["flights"].sum()):,}')
    print(f'Weather matched: {int(weather["weather_matched_flights"].sum()):,}')
    print(f'Unmatched: {int(weather["flights"].sum() - weather["weather_matched_flights"].sum()):,}')
    print('Note: airline, hourly, and weather tables are alternative aggregations of the same flights; never add their totals together.')


if __name__ == '__main__':
    main()
