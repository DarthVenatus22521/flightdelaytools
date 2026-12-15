# Technical Report: Nationwide Airline Arrival Delays

**STAT 386 · Fall 2026 · FlightDelayTools**  
**Author:** Spencer Hales (individual project, with instructor approval)  
**Observation period:** January 2025–September 2026

**[Explore the live Streamlit dashboard](https://flightdelaytools.streamlit.app/)** · [GitHub repository](https://github.com/DarthVenatus22521/flightdelaytools)

## Motivating question

**How do arrival-delay rates vary across U.S. departure airports, airlines, seasons, scheduled departure times, and historical weather conditions—and how well can schedule information available before departure predict a delay?**

Arrival delays affect passengers and airline operations, but a single overall delay percentage can obscure important differences across airports, times, and operating conditions. This project builds a reusable Python package and a custom flight-weather dataset to explore those differences. The aim is descriptive inference and transparent predictive evaluation, **not** a causal estimate of weather effects or an operational delay-warning service.

## Data sources and custom dataset construction

The unit of observation in the primary dataset is **one flight record** from the [Bureau of Transportation Statistics (BTS) Reporting Carrier On-Time Performance collection](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ). The analysis uses 21 monthly BTS extracts, January 2025 through September 2026, representing 12,300,617 reported flights departing from 362 airports. These records are not a census of all U.S. flights.

I combined BTS records with [Open-Meteo's Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api), using airport coordinates and time zones from the airport catalog produced by `examples/build_airport_catalog.py`. The weather source provides hourly **gridded historical estimates** near each departure airport, rather than guaranteed on-site instrument measurements. The custom dataset is the result of joining these separately sourced flight and weather records; it was not already available in this form.

### Collection and processing workflow

1. Download and extract BTS monthly data with `examples/download_bts_data.py`.
2. Create a 362-airport coordinate and IANA time-zone catalog with `examples/build_airport_catalog.py`.
3. Retrieve and validate cached historical hourly weather for each departure airport with `examples/download_weather.py`.
4. Convert scheduled local departure dates and HHMM times to UTC and join the relevant departure-airport weather hour using `examples/merge_flight_weather.py`.
5. Save 21 processed monthly Parquet datasets and create smaller grouped summaries with `examples/export_dashboard_data.py`.
6. Prepare eligible arrivals for modeling and evaluate the chronological prediction workflow with `examples/predict_delays.py --nationwide`.

All flight records were retained during merging. Missing and ambiguous times were flagged, not imputed, and the monthly join checked that records were not duplicated. Airport histories were validated for expected hourly timestamps; the last four unmatched records involve ambiguous local departure times during the November 2, 2025 daylight-saving transition. Collection and final validation were completed by December 14, 2026.

### Verified data quality

| Check | Result |
|---|---:|
| BTS records retained | 12,300,617 |
| Departure airports represented | 362 |
| Airports with downloaded historical weather | 362 |
| Flights with a matched weather hour | 12,300,613 |
| Match rate | 99.99997% |
| Unmatched: ambiguous scheduled local times | 4 |
| Unmatched: unavailable airport weather or missing valid hour | 0 |

Weather-hour matching does not prove every gridded weather value is accurate. Previous field audits found no missing temperature, precipitation, or wind-speed values among the matched records audited at that time; this is not a claim that all eight weather fields underwent a final exhaustive missingness audit.

### Key variables and statistical definitions

| Variable | Meaning |
|---|---|
| `FlightDate`, `Origin`, `Dest`, `Reporting_Airline` | Date, departure airport, destination, and reporting carrier |
| `CRSDepTime` | Scheduled local departure HHMM, used to construct the UTC weather join key |
| `ArrDelay` | Arrival delay in minutes; negative values indicate earlier-than-scheduled arrival |
| `Cancelled`, `Diverted` | Indicators for cancellation and diversion |
| `weather_time_utc` | UTC hour used for the historical weather join |
| `temperature_2m`, `precipitation`, `wind_speed_10m` | Selected hourly gridded weather measurements |
| `weather_matched`, `weather_status` | Weather join success and reason for unmatched observations |

An **eligible arrival** is a flight that was not cancelled or diverted and has a recorded arrival delay. An **arrival delay** means arriving **at least 15 minutes late**. Arrival-delay rates use eligible arrivals as their denominator, while cancellation rates use all flight records in the group. Airports are grouped by **departure** airport, and airline comparisons use the **reporting** airline. These definitions avoid treating cancellations or missing arrival times as on-time arrivals.

## Exploratory analysis

The nationwide dashboard groups **the same flight population** by month, airport, reporting airline, scheduled departure hour, and dry-versus-precipitation weather. Rates are computed by dividing aggregated counts by the corresponding eligible-arrival denominator; group percentages are not averaged without weighting.

<!-- BEGIN AUTO EDA -->
### Monthly patterns

![Nationwide monthly arrival delay rates](assets/nationwide_monthly_delay.png)

*Figure 1. Monthly nationwide arrival-delay percentages, January 2025–September 2026; rates use eligible arrivals as their denominator.*

The highest observed monthly delay rate was **28.89% in 2025-07**, while the lowest was **16.63% in 2025-09**. Monthly variation is descriptive; the figure does not isolate the effect of season from changes in carriers, schedules, or weather.

### Differences among busy departure airports

![Arrival delay rates at the 15 busiest airports](assets/nationwide_busiest_airports.png)

*Figure 2. The 15 airports with the most BTS departure records; arrival-delay rates use eligible arrivals.*

Among the 15 busiest departure airports, **DFW** had the highest arrival delay rate (**28.32%**) and **LAX** the lowest (**19.21%**). This comparison describes the observed flight mix, not a controlled comparison of airport operational quality.

### Historical precipitation and arrival delays

![Dry versus precipitation arrival delays](assets/nationwide_precipitation.png)

*Figure 3. Arrival-delay rates grouped by whether the matched departure-airport weather hour reported precipitation above zero.*

The arrival-delay rate was **33.14%** for eligible arrivals associated with a precipitation hour (**n = 1,793,252**) and **21.01%** for eligible arrivals associated with a dry hour (**n = 10,258,685**). These rates are **unadjusted associations**, not a causal effect estimate.
<!-- END AUTO EDA -->

The weather comparison is an **unadjusted association**. A difference between wet and dry flight-delay rates could be related to season, congestion, route mix, airline operations, or other factors; it should not be interpreted as the causal effect of precipitation. The airport and airline comparisons likewise reflect differing schedules, passenger markets, and flight exposure, not a standardized performance ranking.

## Predictive modeling

For a separate predeparture prediction task, I modeled the probability of an arrival delay of at least 15 minutes, **conditional on an eligible arrival**. Predictors include reporting airline, origin, destination, scheduled departure hour, day of week, and month. The model deliberately does **not** use historical observed weather that might be unavailable at the time an advance forecast is made.

Data were split chronologically, rather than randomly across future and past dates:

| Stage | Dates | Eligible flights used |
|---|---|---:|
| Training population | Jan–Dec 2025 | 6,879,484 |
| Reproducible model-fitting sample | Jan–Dec 2025 | 1,031,923 (approximately 15%) |
| Validation | Jan–Jun 2026 | 3,402,621 (all eligible) |
| Held-out test | Jul–Sep 2026 | 1,769,836 (all eligible) |

I compared a majority-class baseline against logistic regression and selected logistic regression using **validation ROC-AUC**, without using the held-out test period to select the model.

![Validation ROC-AUC: baseline versus logistic regression](assets/validation_roc_auc.png)

*Figure 4. The logistic regression achieved validation ROC-AUC 0.6349 versus 0.5000 for the majority-class baseline. Values were obtained from the completed model-evaluation run.*

### Held-out model results

| Metric | Final test result |
|---|---:|
| Accuracy | 0.7392 |
| Precision at 0.50 threshold | 0.5076 |
| Recall at 0.50 threshold | **0.0311** |
| ROC-AUC | **0.6655** |
| Average precision | 0.3942 |
| Brier score | 0.1818 |
| Actual delay rate | 26.1002% |

![Held-out test confusion matrix](assets/test_confusion_matrix.png)

*Figure 5. At the default 0.50 threshold, the model correctly flagged 14,385 delayed flights but missed 447,545 delayed flights. It also produced 13,953 false positives and 1,293,953 true negatives.*

A test ROC-AUC above 0.5 indicates some discrimination, but **3.11% recall** means the default binary decision rule identifies very few actual delayed flights. Precision of 50.76% refers only to the limited subset classified as delayed. Probability outputs may be informative for exploring relative risk, but this model should not be advertised as a dependable flight-alert system. Choosing a lower threshold would require validation-based assessment of the false-alarm/recall tradeoff; no alternative threshold is claimed as selected here.

## Answer to the motivating question

The evidence shows meaningful differences in observed arrival-delay rates across departure airports, months, and historical weather conditions. Among the 15 busiest departure airports, the rate ranged from **19.21% at LAX to 28.32% at DFW**. Nationwide monthly rates ranged from **16.63% in September 2025 to 28.89% in July 2025**. Flights associated with precipitation hours had a **33.14%** delay rate, compared with **21.01%** during dry hours; this unadjusted difference does not establish causality. Schedule-related variables also provided some predictive discrimination: logistic regression improved validation ROC-AUC over the majority-class baseline, but its held-out recall was only **3.11%** at the 0.50 threshold. Together, the findings support **descriptive comparisons and cautious probability exploration**, not causal claims or reliable individual flight warnings.

## Limitations, responsible use, and next steps

- **Coverage:** BTS reporting-carrier data omit portions of U.S. aviation; findings should not be generalized to every flight or airport.
- **Weather measurement:** Open-Meteo supplies location-based historical estimates; these may differ from actual conditions on the runway, along a route, or at the destination.
- **Observational confounding:** Weather comparisons do not adjust for seasonality, airport congestion, airline mix, or prior operational disruptions.
- **Prediction population:** Results apply to flights with eligible recorded arrivals, not cancellations or diversions. Model performance may change in later years or different market conditions.
- **Software and reproducibility:** The full flight-level and hourly-weather datasets are not included in Git due to size; source links, acquisition/processing scripts, model files, and small **real aggregate** datasets are available. The synthetic demonstration data are explicitly artificial.
- **Future improvements:** Compare calibrated probabilities and validation-selected thresholds, examine airport-group performance, and incorporate information genuinely available before departure (such as operational forecasts).

No personal passenger records are used. Redistribution and use of the weather service should respect the [provider's terms](https://open-meteo.com/en/terms).

## Reproducibility and project links

- **[Hosted Streamlit dashboard](https://flightdelaytools.streamlit.app/)**
- [GitHub repository](https://github.com/DarthVenatus22521/flightdelaytools)
- [API reference](api.md)
- [Reproduction examples](examples.md)
- [Nationwide data and model results](results.md)
- [BTS source data](https://transtats.bts.gov/PREZIP/)
- [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api)

The full 21-month acquisition-and-merge pipeline is documented in the example scripts. Readers can use the [publicly hosted Streamlit dashboard](https://flightdelaytools.streamlit.app/) without installing the package or downloading the large flight-level datasets. The dashboard can also be run locally from the GitHub repository using `uv sync` followed by `uv run streamlit run streamlit_app.py`.

## Contributions and AI assistance

This was an **individual project completed with Dr. Kerby's approval**. I was responsible for specifying the question, building and executing the data collection and cleaning pipeline, validating the resulting flight-weather dataset, conducting the analysis and modeling, checking test outputs, and maintaining the repository and documentation.

I used **OpenAI ChatGPT substantially** to assist with Python code drafting and debugging, package and Streamlit design, documentation edits, and interpretation and presentation of model results. I reviewed and executed the code myself, checked downloaded data and weather matches against program outputs, reran automated tests and documentation builds, and verified installation from a fresh GitHub clone. Results above are from executed analyses rather than invented outputs. AI-generated explanations, plots, and suggested methods were checked against the observed project results before inclusion.
