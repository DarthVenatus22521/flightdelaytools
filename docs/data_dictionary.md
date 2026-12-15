# Data Dictionary and Dataset Access

**FlightDelayTools · STAT 386 Fall 2026**  
**Study period:** January 2025–September 2026 (21 months)  
**Primary observation:** one BTS reporting-carrier flight record; weather is joined by departure airport and scheduled departure hour in UTC.

This page describes the custom BTS–Open-Meteo flight-weather dataset, its key variables, the **real aggregated Parquet files distributed with the repository**, and the separate **synthetic demonstration data**. For analysis and interpretation, see the [Technical Report](technical_report.md) and [Nationwide Results](results.md).

## 1. Sources, access, and data lineage

| Stage | Source or path | Unit of observation | Availability |
|---|---|---|---|
| Raw airline activity | [BTS Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ); [BTS pre-zipped files](https://transtats.bts.gov/PREZIP/) | One reported flight | Public source; downloaded monthly files stored locally at `data/nationwide/monthly/` |
| Airport catalog | `data/nationwide/airport_catalog.csv`, created by `examples/build_airport_catalog.py` | One departure airport | Generated locally; contains location/time-zone lookup information |
| Historical weather | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), queried at airport coordinates | One airport × UTC hour | Public API; airport Parquet histories cached locally at `data/nationwide/weather/` |
| Custom merged dataset | `data/nationwide/processed/YYYY_MM.parquet`, created by `examples/merge_flight_weather.py` | One BTS flight plus its matching departure-airport weather hour, where available | 21 processed files generated locally; not committed because of size |
| Published real aggregates | `examples/data/nationwide_*.parquet`, created by `examples/export_dashboard_data.py` | One grouped summary row | Included in the public GitHub repository; direct downloads below |
| Synthetic demonstration | `examples/data/demo_flight_weather.parquet` | One **artificial** flight record | Included in GitHub; **not** real BTS flight observations |

**Collection and validation:** Final nationwide weather acquisition, merging, and summary export were validated on December 14, 2026. Data coverage is January 2025–September 2026; Open-Meteo hourly requests include a buffer from December 31, 2024 through October 2, 2026 to support timezone conversion. See the [acquisition and reproduction workflow](examples.md) for executable commands. Public data are subject to the respective providers' access and usage terms.

### Final verified coverage

| Quality check | Result |
|---|---:|
| Monthly BTS files | 21 |
| Flight records retained | **12,300,617** |
| Distinct BTS departure airports | **362** |
| Airports with downloaded historical weather | **362** |
| Flights matched to an hourly weather record | **12,300,613 (99.99997%)** |
| Flights unmatched | **4** |

The four unmatched flight records have ambiguous scheduled local departure times during the November 2, 2025 daylight-saving transition. No airport lacked a downloaded weather history, and no valid, unambiguous departure timestamp lacked an available weather hour. All flight records were retained; missing weather was not filled with fabricated values. **Successful matching does not establish that each weather measurement is complete or perfectly accurate.**

## 2. Key BTS flight fields

These are the principal BTS fields used in joining, descriptive analysis, and model preparation. The raw BTS source may contain additional fields; this table is a **project-focused dictionary**, not a claim to enumerate every column in every raw file.

| Field in merged data | Meaning | Type / unit | Notes |
|---|---|---|---|
| `FlightDate` | Flight's calendar date | Date | Used with departure time and origin timezone |
| `Origin` | Departure airport | Three-letter airport code | Basis for airport grouping and weather lookup |
| `Dest` | Destination airport | Airport code | Used as a schedule-based model predictor |
| `Reporting_Airline` | BTS reporting air carrier | Carrier code | Not necessarily the marketed airline brand |
| `CRSDepTime` | Scheduled local departure | HHMM numeric notation | `2400` represents midnight; **not** a UTC timestamp |
| `ArrDelay` | Reported arrival lateness relative to schedule | Minutes, signed | Negative values indicate early arrivals; can be missing |
| `Cancelled` | Flight cancellation indicator | 0/1 | Cancelled flights remain in the dataset but are not eligible arrivals |
| `Diverted` | Flight diversion indicator | 0/1 | Diverted flights are excluded from eligible arrival-delay rate |

### Derived flight and join fields

| Field or concept | Definition | Type / unit | Handling |
|---|---|---|---|
| `scheduled_departure_utc` | Scheduled local `FlightDate` and `CRSDepTime` localized using the origin airport's IANA timezone, then converted to UTC | Timezone-aware datetime | Can be missing for invalid, ambiguous, or nonexistent local clock times |
| `weather_time_utc` | `scheduled_departure_utc` rounded **down** to the hour | Timezone-aware datetime (UTC) | Join key with `Origin` |
| `weather_matched` | Whether a flight successfully joined to a weather hour | Boolean | `True` for 12,300,613 flights |
| `weather_status` | Explanation for successful or unsuccessful join | Category | `matched`, `airport_weather_unavailable`, `invalid_or_ambiguous_departure_time`, or `hour_not_found` |
| Eligible arrival | Not cancelled, not diverted, and numeric `ArrDelay` is present | Boolean, derived in analysis | Denominator for delay rates |
| Arrival delayed ≥15 min | Eligible arrival whose `ArrDelay` is at least 15 | Boolean, derived in analysis | Numerator for delay rates |
| Scheduled departure hour | Valid `CRSDepTime` converted to hour 0–23 | Integer or missing | `2400` is mapped to hour 0; invalid HHMM values remain unknown |

A flight's `weather_time_utc` represents the **scheduled departure hour at its origin airport**, not the weather at its destination, its actual takeoff time, or the entire route.

## 3. Historical weather fields

The cached Open-Meteo hourly histories contain the following fields; they are merged onto flights using departure airport and UTC hour. These are **gridded historical estimates**, not confirmed measurements from airport instruments.

| Field | Description | Unit / interpretation |
|---|---|---|
| `temperature_2m` | Air temperature 2 meters above ground | °C (API default) |
| `relative_humidity_2m` | Relative humidity 2 meters above ground | % |
| `precipitation` | Total modeled precipitation during the hourly period | mm |
| `rain` | Rain amount during the hourly period | mm |
| `snowfall` | Snowfall in hourly period | cm (Open-Meteo API convention) |
| `wind_speed_10m` | Wind speed at 10 meters above ground | km/h (API default) |
| `wind_gusts_10m` | Wind gust speed at 10 meters above ground | km/h (API default) |
| `weather_code` | WMO-style weather condition code | Integer code; refer to [Open-Meteo documentation](https://open-meteo.com/en/docs/historical-weather-api) |

The acquisition script does not request alternate measurement units; the table lists the API's standard conventions. Weather may vary locally at an airport, along a flight path, or at the arrival destination. Do not interpret a wet-versus-dry descriptive difference as a causal estimate.

## 4. Public real-data aggregates — direct downloads

These are **three alternative groupings of the same 12,300,617 flight records**. They are compact and contain real aggregated BTS/Open-Meteo statistics, but **are not individual flight-level data**. Each is published as a Parquet file in GitHub.

| File (download) | Grouped by | Rows in final export | Approx. size |
|---|---|---:|---:|
| [Airport × airline × month](https://github.com/DarthVenatus22521/flightdelaytools/raw/refs/heads/main/examples/data/nationwide_airport_airline_month.parquet) | `month`, `Origin`, `Reporting_Airline` | 30,850 | 0.30 MiB |
| [Airport × departure hour × month](https://github.com/DarthVenatus22521/flightdelaytools/raw/refs/heads/main/examples/data/nationwide_airport_hour_month.parquet) | `month`, `Origin`, `departure_hour` | 75,152 | 0.60 MiB |
| [Airport × weather condition × month](https://github.com/DarthVenatus22521/flightdelaytools/raw/refs/heads/main/examples/data/nationwide_airport_weather_month.parquet) | `month`, `Origin`, `weather_condition` | 14,227 | 0.39 MiB |

### Grouping columns

| Column | Present in | Definition |
|---|---|---|
| `month` | All three summaries | `YYYY-MM` string derived from the monthly processed file |
| `Origin` | All three summaries | BTS departure airport code; missing origin is represented as `UNKNOWN` in exporter |
| `Reporting_Airline` | Airline summary | BTS reporting carrier code; missing carrier becomes `UNKNOWN` |
| `departure_hour` | Hour summary | Scheduled **local** departure hour, 0–23; may be missing for invalid time |
| `weather_condition` | Weather summary | `Dry` when matched `precipitation == 0`; `Precipitation` when matched precipitation > 0; otherwise `Unknown` |

### Common numeric columns in all three summaries

Each entry is a **count or sum within that summary row**, not a flight-level observation.

| Column | Definition | Unit |
|---|---|---|
| `flights` | Number of BTS flight records in group | Flights |
| `cancelled_flights` | Number with `Cancelled == 1` | Flights |
| `diverted_flights` | Number with `Diverted == 1` | Flights |
| `eligible_arrivals` | Number not cancelled/diverted with nonmissing numeric `ArrDelay` | Flights |
| `delayed_arrivals` | Eligible arrivals with `ArrDelay >= 15` | Flights |
| `weather_matched_flights` | Flights with `weather_matched == True` | Flights |
| `arrival_delay_minutes_sum` | Sum of `ArrDelay` among eligible arrivals | Minutes; **signed** |

The weather summary has **six additional columns**:

| Column | Definition | Unit |
|---|---|---|
| `temp_sum` | Sum of available matched `temperature_2m` values | °C summed across observations |
| `temp_observations` | Number of matched flights with nonmissing temperature | Flight-linked observations |
| `wind_sum` | Sum of available matched `wind_speed_10m` values | km/h summed across observations |
| `wind_observations` | Number of matched flights with nonmissing wind speed | Flight-linked observations |
| `precipitation_sum` | Sum of available matched `precipitation` values | mm summed across flight-linked observations |
| `precipitation_observations` | Number of matched flights with nonmissing precipitation | Flight-linked observations |

**Interpretation of weather sums:** the same airport-hour weather value may be attached to multiple flight records. Consequently, the weather sums count **flight-linked measurements**. They do not equal distinct hourly weather totals or physical precipitation accumulated over an airport's study period. To compute flight-weighted mean temperature, use `sum(temp_sum) / sum(temp_observations)` after selecting the desired group; similarly for wind and precipitation.

### Calculating meaningful rates

For any set of summary rows, **sum counts first**:

- **Arrival-delay rate (%)** = `100 * sum(delayed_arrivals) / sum(eligible_arrivals)`.
- **Cancellation rate (%)** = `100 * sum(cancelled_flights) / sum(flights)`.
- **Weather match rate (%)** = `100 * sum(weather_matched_flights) / sum(flights)`.
- **Mean arrival delay (minutes)** = `sum(arrival_delay_minutes_sum) / sum(eligible_arrivals)`.

If a denominator is zero, report the rate as undefined rather than zero. Do **not** average group percentages without their denominators, and do **not** add totals from the three alternative summary tables together.

### Read an aggregate directly from GitHub

From an installed environment, read the tracked repository file:

```python
import pandas as pd

summary = pd.read_parquet(
    "examples/data/nationwide_airport_airline_month.parquet"
)
delayed = summary["delayed_arrivals"].sum()
eligible = summary["eligible_arrivals"].sum()
print(f"Arrival delay rate: {100 * delayed / eligible:.2f}%")
```

This uses **real** aggregates. To learn the public package functions from executed examples using **synthetic** records instead, follow the [Executed Tutorial](tutorial.md).

## 5. Synthetic demonstration dataset

[Download `demo_flight_weather.parquet`](https://github.com/DarthVenatus22521/flightdelaytools/raw/refs/heads/main/examples/data/demo_flight_weather.parquet).

This file contains **24,000 synthetic flight and weather records** used for reproducible function demonstrations and testing. Its airport names, patterns, and delay rates are simulated; they are **not evidence about real flight or airport performance**. The synthetic file is the input to the automatically executed [Tutorial](tutorial.md).

## 6. Rebuild the custom dataset and aggregates

From a fresh repository clone, run `uv sync`, then use the documented [reproduction instructions](examples.md). The full historical workflow is:

```bash
uv run python examples/download_bts_data.py
uv run python examples/build_airport_catalog.py
uv run python examples/download_weather.py
uv run python examples/merge_flight_weather.py
uv run python examples/export_dashboard_data.py
```

The original 21 monthly merged datasets are **not included in the GitHub checkout**. Recreating them requires downloading the public-source records and historical weather, with substantial storage, processing time, and API usage. The three small aggregated Parquet tables and synthetic demo are already present in the repository, so reviewing the results or running the hosted [Streamlit application](https://flightdelaytools.streamlit.app/) does not require that reconstruction.

## 7. Scope and responsible interpretation

BTS reporting-carrier records do not cover every U.S. flight, and the joined airport-hour weather represents the departure airport rather than in-flight conditions. Cancellations/diversions are kept for relevant descriptive rates but excluded from eligible-arrival delay outcomes. Four ambiguous local departure times remain unmatched rather than being assigned guessed UTC times. The predeparture predictive model uses schedule-related features, **not** weather observed retrospectively. See [Results and limitations](results.md) for the detailed methodology and validation.

**Sources:** [BTS On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ), [BTS PREZIP](https://transtats.bts.gov/PREZIP/), [Open-Meteo Historical API](https://open-meteo.com/en/docs/historical-weather-api), and [FlightDelayTools data export source code](https://github.com/DarthVenatus22521/flightdelaytools/blob/main/examples/export_dashboard_data.py).
