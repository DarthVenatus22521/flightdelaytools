
# FlightDelayTools

A Python package for exploring, visualizing, and predicting
U.S. airline arrival delays.

FlightDelayTools combines airline performance data from the
Bureau of Transportation Statistics (BTS) with historical
airport weather data from Open-Meteo.

## Features

- Download and clean historical airline data.
- Compare arrival delays and cancellations across airports.
- Visualize monthly trends and scheduled departure patterns.
- Build a custom flight-and-weather dataset.
- Train and evaluate airline delay classification models.
- Explore results through an interactive Streamlit dashboard.

## Installation

### Using uv

```bash
git clone https://github.com/DarthVenatus22521/flightdelaytools.git
cd flightdelaytools
uv sync --extra dev
```

### Using pip

```bash
git clone https://github.com/DarthVenatus22521/flightdelaytools.git
cd flightdelaytools
python -m pip install -r requirements.txt
```

The package can also be installed directly from GitHub:

```bash
python -m pip install git+https://github.com/DarthVenatus22521/flightdelaytools.git
```

Private repositories require appropriate GitHub access.

## Quick Start

```python
import pandas as pd

from flightdelaytools import (
    clean_flight_data,
    compare_airports,
)

flights = pd.read_parquet(
    "examples/data/demo_flight_weather.parquet"
)

cleaned = clean_flight_data(flights)
summary = compare_airports(cleaned)

print(summary)
```

The included demonstration data are fully synthetic.
They are provided to test the package without downloading
the complete BTS dataset.

## Interactive Dashboard

Run the application locally:

```bash
uv run streamlit run streamlit_app.py
```

The application supports historical flight performance,
weather analysis, cancellation summaries, and delay prediction.

## Data Sources

**Bureau of Transportation Statistics**

Reporting Carrier On-Time Performance dataset:

https://transtats.bts.gov/PREZIP/

**Open-Meteo**

Historical Weather API:

https://open-meteo.com/en/docs/historical-weather-api

The custom dataset combines airport departure records with
hourly historical weather data.

Weather relationships are observational. They should not
be interpreted as evidence of causation.

## Documentation

- [Examples](examples.md)
- [API Reference](api.md)

## Source Code

https://github.com/DarthVenatus22521/flightdelaytools
