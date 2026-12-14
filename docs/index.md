# FlightDelayTools

FlightDelayTools is an installable Python package and interactive dashboard for exploring **U.S. airline arrival delays, cancellations, and historical airport weather**. The project uses the Bureau of Transportation Statistics (BTS) Reporting Carrier On-Time Performance dataset and the Open-Meteo Historical Weather API.

## Project at a glance

| Nationwide study (January 2025–September 2026) | Verified result |
|---|---:|
| Flight records | **12,300,617** |
| BTS departure airports | **362** |
| Airports with cached historical weather | **342** |
| Flights matched to historical weather | **12,294,988 (99.95%)** |
| Flights without a weather match | **5,629** |

All flight records were retained, including 5,625 records at airports without downloaded weather and four departures with ambiguous local times during the November 2025 daylight-saving transition. No valid timestamp with an available airport-weather file was missing its corresponding hourly weather record.

These figures describe the BTS-reporting flight population, **not all U.S. aviation activity**. See [Results and limitations](results.md).

## Features

- Download, validate, clean, and summarize monthly BTS records.
- Build an airport coordinate/time-zone catalog and merge flights with historical hourly weather.
- Compare airport and reporting-airline arrival-delay and cancellation rates.
- Explore monthly, scheduled-departure-hour, and weather-condition patterns.
- Fit and evaluate a schedule-only arrival-delay model using chronological periods.
- Use a four-tab Streamlit application with a **real nationwide** mode and a **clearly labeled synthetic demo**.
- Inspect reusable Python functions in the [API reference](api.md).

## Installation

Clone [the GitHub repository](https://github.com/DarthVenatus22521/flightdelaytools) and run:

```bash
uv sync --extra dev
uv run pytest -q
```

Alternatively:

```bash
python -m pip install -r requirements.txt
```

Direct installation:

```bash
python -m pip install git+https://github.com/DarthVenatus22521/flightdelaytools.git
```

## Quick start

The repository includes 24,000 **synthetic** flights for testing without downloading the large original dataset:

```python
import pandas as pd
from flightdelaytools import clean_flight_data, compare_airports

raw = pd.read_parquet("examples/data/demo_flight_weather.parquet")
cleaned = clean_flight_data(raw)
print(compare_airports(cleaned))
```

The synthetic records do not describe real airline performance.

## Interactive dashboard

```bash
uv run streamlit run streamlit_app.py
```

Use the sidebar **Dataset** selector to switch between the real nationwide summaries and the synthetic demonstration. Both modes include Historical Trends, Weather Analysis, Cancellations, and Predictions. The real mode uses small precomputed aggregates instead of loading the 12.3-million-row dataset into Streamlit.

The original three-airport model is preserved separately from the nationwide model. Prediction probabilities are conditional on an operated flight having a valid arrival record; they are **not** real-time weather forecasts or cancellation predictions.

## Data and methods

- [BTS on-time performance data](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ)
- [BTS pre-zipped monthly files](https://transtats.bts.gov/PREZIP/)
- [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api)

Download instructions, model evaluation, missingness caveats, and reproduction commands are documented in [Examples](examples.md) and [Results and limitations](results.md).

## Documentation pages

- [Examples and reproducibility](examples.md)
- [Nationwide results and limitations](results.md)
- [API reference](api.md)
- [GitHub source code](https://github.com/DarthVenatus22521/flightdelaytools)
