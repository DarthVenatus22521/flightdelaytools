
# Examples

These examples demonstrate the main FlightDelayTools workflows.

## Analyze the synthetic dataset

The repository includes a small synthetic dataset containing
24,000 artificial flight records.

```python
import pandas as pd

from flightdelaytools import (
    clean_flight_data,
    compare_airports,
    compare_airlines,
)

raw = pd.read_parquet(
    "examples/data/demo_flight_weather.parquet"
)

flights = clean_flight_data(raw)

print(compare_airports(flights))
print(compare_airlines(flights))
```

All results from this dataset are artificial and must not
be interpreted as actual airline statistics.

## Visualize arrival delays

```python
import matplotlib.pyplot as plt

from flightdelaytools import (
    plot_delay_rates,
    compare_airports,
)

summary = compare_airports(flights)

ax = plot_delay_rates(summary, "origin")
ax.figure.tight_layout()

plt.show()
```

## Reproduce the full analysis

Download BTS monthly records:

```bash
uv run python examples/download_bts_data.py
```

Combine the monthly datasets:

```bash
uv run python examples/combine_months.py
```

Download historical airport weather:

```bash
uv run python examples/download_weather.py
```

Create the custom flight-and-weather dataset:

```bash
uv run python examples/merge_flight_weather.py
```

Generate descriptive results:

```bash
uv run python examples/quickstart.py data/airport_data_combined.csv
```

## Predict airline delays

After preparing the complete real dataset, train and
evaluate the predictive models:

```bash
uv run python examples/predict_delays.py
```

This example uses chronological train, validation, and
test periods to reduce temporal data leakage.

The model predicts arrival delays of at least 15 minutes,
conditional on the flight operating and having a valid
recorded arrival.

## Run automated tests

```bash
uv run python -m pytest -q
```

## Launch the interactive dashboard

```bash
uv run streamlit run streamlit_app.py
```

Select either the complete local dataset or the synthetic
demonstration dataset when available.
