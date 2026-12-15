# FlightDelayTools — Nationwide Airline Delay Analysis

FlightDelayTools is an installable Python package for cleaning, analyzing, visualizing, and modeling U.S. airline arrival delays. It combines [Bureau of Transportation Statistics (BTS) Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ) records with hourly historical weather from [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api).

**[Launch the live Streamlit dashboard](https://flightdelaytools.streamlit.app/)** · [Technical report](https://darthvenatus22521.github.io/flightdelaytools/technical_report/) · [Documentation and API reference](https://darthvenatus22521.github.io/flightdelaytools/) · [Source code](https://github.com/DarthVenatus22521/flightdelaytools)

## Verified nationwide study

The study covers **January 2025–September 2026** (21 monthly BTS files):

| Measure | Verified result |
|---|---:|
| Flight records retained | 12,300,617 |
| BTS departure airports represented | 362 |
| Airports with locally cached historical weather | 362 |
| Flight records matched to an airport-weather hour | 12,300,613 (99.99997%) |
| Records without airport weather | 0 |
| Ambiguous scheduled departure timestamps | 4 |
| Valid departure timestamps with no corresponding weather hour | 0 |

All BTS flight records were retained; missing weather was **not** imputed. Historical weather files are available for all 362 departure airports. Only four flights could not be matched to a unique weather hour because their scheduled local departure times were ambiguous during the November 2, 2025 daylight-saving transition. The 99.99997% rate describes successful airport-hour joins, not completeness or accuracy of every individual weather measurement.

A schedule-only logistic regression model was trained on a reproducible 15% sample of eligible 2025 arrivals (**1,031,923** training flights). The selected model was evaluated on a fully held-out July–September 2026 test set (**1,769,836** eligible flights): **ROC-AUC 0.6655**, **average precision 0.3942**, **Brier score 0.1818**, and **recall 0.0311** at the default 0.50 threshold. These results describe predictive limitations; the model is **not** an operational flight-alert system.

See [Study results and limitations](https://darthvenatus22521.github.io/flightdelaytools/results/) for definitions, validation, and modeling details.

## Install and test

```bash
# From a clone of this repository
uv sync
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

## Run the Interactive Dashboard

FlightDelayTools includes a publicly hosted, four-tab Streamlit dashboard. **[Open the live app](https://flightdelaytools.streamlit.app/)** to explore the included datasets without installing Python or downloading the full historical flight records.

The dashboard can also run locally from a clone of this repository:

**Install and launch locally:**

```bash
git clone https://github.com/DarthVenatus22521/flightdelaytools.git
cd flightdelaytools
uv sync
uv run streamlit run streamlit_app.py
```

Streamlit will open the dashboard in your browser, typically at `http://localhost:8501`.

The sidebar provides two dataset options:

- **Real nationwide BTS + historical weather:** Aggregated statistics representing 12,300,617 BTS flight records across 362 departure airports.
- **Synthetic demonstration (24,000 flights):** Artificial flight and weather observations provided for testing and exploration.

Both modes include Historical Trends, Weather Analysis, Cancellations, and Predictions. The application also includes the corresponding trained prediction models.

The complete nationwide flight-level dataset is not required to run the dashboard because the repository includes compact, precomputed summary files.

**Hosted application:** [https://flightdelaytools.streamlit.app/](https://flightdelaytools.streamlit.app/) (Streamlit Community Cloud). The local-run commands above remain available for reproducibility.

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
| `nationwide_model.joblib` | Nationwide prediction model used by the dashboard |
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
