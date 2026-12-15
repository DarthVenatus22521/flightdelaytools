# Examples and reproducibility

Work from the repository root. Large raw and merged datasets are downloaded or generated locally and are not committed to the repository.

## 1. Install and verify

```bash
uv sync --extra dev
uv run pytest -q
```

## 2. Explore the included synthetic dataset

The demonstration file contains **24,000 artificial records** and is intended for reproducing examples and exploring the interface, **not** for estimating actual airline performance.

```python
import pandas as pd
from flightdelaytools import (
    clean_flight_data,
    compare_airports,
    compare_airlines,
)

raw = pd.read_parquet("examples/data/demo_flight_weather.parquet")
flights = clean_flight_data(raw)
print(compare_airports(flights))
print(compare_airlines(flights))
```

To visualize departure-airport delay rates:

```python
import matplotlib.pyplot as plt
from flightdelaytools import plot_delay_rates

summary = compare_airports(flights)
ax = plot_delay_rates(summary, "origin")
ax.figure.tight_layout()
plt.show()
```

## 3. Reproduce the nationwide BTS/weather dataset

The observed study includes monthly BTS departures from **January 2025 through September 2026**. BTS data are available from [TranStats](https://transtats.bts.gov/PREZIP/). Downloading and merging the original data may require substantial local storage and memory; Open-Meteo also imposes API usage limits.

```bash
# Download 21 monthly nationwide BTS extracts
uv run python examples/download_bts_data.py

# Resolve airport coordinates and IANA time zones
uv run python examples/build_airport_catalog.py

# Download and cache historical hourly airport weather
uv run python examples/download_weather.py

# Merge each BTS month against local UTC weather hours
uv run python examples/merge_flight_weather.py
```

The merge preserves cancelled and diverted flights as well as flights without weather; those records are not silently discarded. Airport time zones are used to convert scheduled local departure times to UTC, and ambiguous daylight-saving times are flagged rather than guessed.

**Verified merged result:** The nationwide dataset contains **12,300,617 BTS flight records** from **362 departure airports**. Historical weather was downloaded for all **362 airports**, and **12,300,613 flights (99.99997%)** were successfully matched to an hourly weather record. The remaining **four flights** had ambiguous local scheduled departure times during the November 2, 2025 daylight-saving transition. **No airports were missing downloaded weather files**, and no valid, unambiguous departure timestamp lacked a corresponding weather hour. The match rate measures successful joins, not the accuracy or completeness of every weather measurement. See [Results and limitations](results.md).

### Inspect merge output

The merged month files reside under `data/nationwide/processed/`, with a monthly report at `data/nationwide/processed/merge_summary.csv`.

```python
import pandas as pd

summary = pd.read_csv("data/nationwide/processed/merge_summary.csv")
print(summary.to_string(index=False))
```

## 4. Export compact nationwide dashboard data

```bash
uv run python examples/export_dashboard_data.py
```

The script produces three **alternative** aggregations of the same flights under `examples/data/`:

| File | Grouping | Size from validated export |
|---|---|---:|
| `nationwide_airport_airline_month.parquet` | Month × origin × reporting airline | 0.30 MiB |
| `nationwide_airport_hour_month.parquet` | Month × origin × scheduled departure hour | 0.60 MiB |
| `nationwide_airport_weather_month.parquet` | Month × origin × precipitation category | 0.39 MiB |

Each summary independently represents 12,300,617 flights. **Do not add their flight totals together.** Compute rates from summed numerators and denominators after filtering; do not average percentages across groups.

Weather rows distinguish **Dry**, **Precipitation**, and **Unknown** conditions. Historical observed weather is for descriptive analysis, not a future forecast.

## 5. Train and evaluate the nationwide delay model

```bash
uv run python examples/predict_delays.py --nationwide
```

The predeparture model predicts arrival delays of **15 minutes or more**, conditional on a flight being operated, not diverted, and having a valid arrival-delay observation. It uses **schedule-related inputs**, not observed historical weather as a proxy for information available before departure.

Chronological design:

| Split | Dates | Eligible flights |
|---|---|---:|
| Training source | Jan–Dec 2025 | 6,879,484 |
| Actual sampled training | Jan–Dec 2025 | 1,031,923 (15%) |
| Validation | Jan–Jun 2026 | 3,402,621 |
| Held-out test | Jul–Sep 2026 | 1,769,836 |

The model is selected using validation ROC-AUC, before evaluating on the held-out test set. See [Results and limitations](results.md) for measured metrics and a caution about low recall at the 0.50 classification threshold.

Outputs are stored under `outputs/modeling/nationwide/` and kept separate from the original three-airport model. For local Streamlit use, the selected nationwide model can be copied to the project root:

```bash
cp outputs/modeling/nationwide/best_delay_model.joblib nationwide_model.joblib
```

## 6. Run the Streamlit dashboard

```bash
uv run streamlit run streamlit_app.py
```

The sidebar selects either the real nationwide summary dataset or the **synthetic demonstration (24,000 flights)**. Both are available when their respective files exist. Nationwide predictions use `nationwide_model.joblib` (or the local training output); demonstration predictions use the preserved `model.joblib`.

The app includes Historical Trends, Weather Analysis, Cancellations, and Predictions. You can also [use the publicly hosted Streamlit dashboard](https://flightdelaytools.streamlit.app/) without installing the project locally.

## 7. Original three-airport workflow

The original analysis of **DFW, DEN, and SLC** is retained separately. Its acquisition scripts are located in `examples/three_airport/`; this is a preserved baseline, not part of the 362-airport weather download pipeline.

With its local input data available:

```bash
uv run python examples/predict_delays.py
```

## 8. Run tests and documentation checks

```bash
uv run pytest -q
uv run mkdocs build --strict
```

The documentation site's navigation and source-generated API reference are configured by `mkdocs.yml` and `docs/api.md`.
