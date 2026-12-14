# FlightDelayTools — Nationwide Airline Delay Analysis

FlightDelayTools is an installable Python package for cleaning, analyzing, visualizing, and modeling U.S. airline arrival delays. It combines [Bureau of Transportation Statistics (BTS) Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ) records with hourly historical weather from [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api).

**[Documentation and API reference](https://darthvenatus22521.github.io/flightdelaytools/)** · [Source code](https://github.com/DarthVenatus22521/flightdelaytools)

## Verified nationwide study

The study covers **January 2025–September 2026** (21 monthly BTS files):

| Measure | Verified result |
|---|---:|
| Flight records retained | 12,300,617 |
| BTS departure airports represented | 362 |
| Airports with locally cached historical weather | 342 |
| Flight records matched to an airport-weather hour | 12,294,988 (99.95%) |
| Records without airport weather | 5,625 |
| Ambiguous scheduled departure timestamps | 4 |
| Valid departure timestamps with no corresponding weather hour | 0 |

All BTS flight records were retained; missing weather was **not** imputed. The 20 airports without downloaded weather represented 5,625 flights. This is very high **flight-weighted** coverage, not uniform geographic coverage.

A schedule-only logistic regression model was trained on a reproducible 15% sample of eligible 2025 arrivals (**1,031,923** training flights). The selected model was evaluated on a fully held-out July–September 2026 test set (**1,769,836** eligible flights): **ROC-AUC 0.6655**, **average precision 0.3942**, **Brier score 0.1818**, and **recall 0.0311** at the default 0.50 threshold. These results describe predictive limitations; the model is **not** an operational flight-alert system.

See [Study results and limitations](https://darthvenatus22521.github.io/flightdelaytools/results/) for definitions, validation, and modeling details.

## Install and test

```bash
# From a clone of this repository
uv sync --extra dev
uv run pytest -q
```

For a pip-based install:

```bash
python -m pip install -r requirements.txt
```

The package can also be installed directly:

```bash
python -m pip install git+https://github.com/DarthVenatus22521/flightdelaytools.git
```

## Run the interactive dashboard

```bash
uv run streamlit run streamlit_app.py
```

Select **Real nationwide BTS + historical weather** for aggregated statistics derived from actual BTS records, or **Synthetic demonstration (24,000 flights)** to explore the original example dataset. Synthetic statistics are clearly identified and should not be treated as real airline performance. The nationwide dashboard loads small summary files, not the full 12.3-million-row dataset.

**Hosted dashboard:** Deployment is pending; run locally using the command above until a verified Streamlit URL is added here.

## Reproduce the analysis

The large source data and merged individual-flight records are intentionally excluded from Git. The included synthetic example and compact nationwide dashboard summaries are not substitutes for the original BTS and Open-Meteo files.

```bash
# Download nationwide BTS months and build airport metadata
uv run python examples/download_bts_data.py
uv run python examples/build_airport_catalog.py

# Fetch historical weather (subject to Open-Meteo usage limits)
uv run python examples/download_weather.py

# Merge, audit, and produce compact deployable summaries
uv run python examples/merge_flight_weather.py
uv run python examples/export_dashboard_data.py

# Train a separate nationwide predeparture model
uv run python examples/predict_delays.py --nationwide
```

The original three-airport data acquisition scripts are preserved in `examples/three_airport/`. Run `uv run python examples/predict_delays.py` without `--nationwide` for the original three-airport modeling workflow, provided its local data are available.

## Project layout

| Path | Purpose |
|---|---|
| `src/flightdelaytools/` | Reusable cleaning, analysis, plotting, and modeling functions |
| `examples/` | Reproducible data and modeling scripts |
| `examples/three_airport/` | Preserved original acquisition and merging workflow |
| `examples/data/demo_flight_weather.parquet` | Explicitly synthetic example dataset |
| `examples/data/nationwide_*.parquet` | Small real-data dashboard aggregates |
| `streamlit_app.py` | Four-tab Streamlit dashboard with dataset selector |
| `model.joblib` | Original three-airport prediction model |
| `nationwide_model.joblib` | Deployable nationwide model, when copied from local training output |
| `data/` | Locally downloaded/processed records (not committed) |
| `outputs/` | Local analysis and model output (not committed) |
| `docs/`, `mkdocs.yml` | GitHub Pages documentation and API reference |

## Statistical definitions and caveats

- A delayed arrival is **at least 15 minutes late**.
- The arrival-delay denominator is flights that are **not cancelled, not diverted, and have a recorded arrival-delay value**.
- Cancellation rates use **all flight records** in the relevant group.
- Airport comparisons are based on **departure airport** (`Origin`); airlines are **reporting carriers**.
- The weather analysis relates observed historical conditions to delays. It is **descriptive, not causal**.
- The predeparture prediction model uses schedule-related variables, **not historical observed weather as a future forecast**. It predicts a 15-minute-or-greater arrival delay **conditional on an eligible arrival**, not cancellation or diversion.
- BTS Reporting Carrier On-Time Performance data do **not** represent every flight or every registered airport in the United States.

For full walkthroughs and source-generated docstrings, see [the documentation](https://darthvenatus22521.github.io/flightdelaytools/).
