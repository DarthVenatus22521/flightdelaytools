# Nationwide results and limitations

All values on this page come from completed FlightDelayTools acquisition, merging, and model-evaluation runs. They apply to the **BTS Reporting Carrier On-Time Performance records selected for January 2025–September 2026**, not all U.S. flights.

## Data coverage and merge validation

| Measure | Verified count |
|---|---:|
| Monthly BTS files | 21 |
| Departure airports represented | 362 |
| Total flight records | 12,300,617 |
| Airports with downloaded weather | 362 |
| Flights matched to weather | 12,300,613 |
| Weather match rate | **99.99997%** |
| Total flights without a weather match | 4 |

**Why 4 flights were unmatched:**

| Reason | Count |
|---|---:|
| Airport has no downloaded weather file | 0 |
| Scheduled local departure time was ambiguous | 4 |
| Valid weather hour not found | 0 |

The four ambiguous flights all have scheduled local departure times between 01:19 and 01:50 on **November 2, 2025**, the autumn daylight-saving transition, at **FAI, LAS, and LAX**. Local time during the repeated hour cannot be unambiguously converted to UTC from the schedule alone; those four records were retained and flagged.

For an earlier merge containing 12,224,603 matched flights, an explicit audit found no missing values in `temperature_2m`, `precipitation`, or `wind_speed_10m`. The final merge and dashboard export confirmed **12,300,613 matched flights**, but a full field-by-field missing-value audit of every weather variable after the final acquisition run has **not** been performed or claimed here.

### Coverage interpretation

Weather acquisition reached **all 362 departure airports** represented in the selected BTS records. The flight-to-weather match rate is **99.99997%** (12,300,613 of 12,300,617 flights). The four unmatched flights have ambiguous local departure timestamps, not missing airport weather files. This coverage applies to the selected BTS reporting-carrier population, not every airport or flight in the United States, and does not establish that every gridded weather measurement is complete or perfectly representative of conditions on the runway.

Historical weather was retrieved from [Open-Meteo's Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) at airport coordinates. These are gridded historical estimates, **not** necessarily direct on-airport instrument observations. Airport weather can differ from conditions encountered en route or at the destination.

## Statistical definitions

- **Arrival delayed:** reported `ArrDelay` of **at least 15 minutes**.
- **Eligible arrival:** a flight that is not cancelled, not diverted, and has a valid `ArrDelay` value.
- **Arrival-delay rate:** delayed eligible arrivals divided by all eligible arrivals in the group.
- **Cancellation rate:** cancelled records divided by all flight records in the group.
- **Weather match rate:** successfully merged airport-hour weather rows divided by all flight records.
- **Airport grouping:** departure airport (`Origin`). Airline comparisons group by the BTS reporting airline, not marketing carrier.

Averaging independently calculated group percentages can produce misleading overall rates. The dashboard aggregates underlying counts before calculating its percentages.

## Nationwide predictive modeling

The model's target is an arrival delay of at least 15 minutes **conditional on an eligible arrival**. Cancelled, diverted, and otherwise ineligible arrival records are not modeling targets. The deployed model uses schedule and route information rather than weather observed after departure; it does not incorporate live flight status, weather forecasts, or operational disruptions.

### Chronological design

| Dataset | Period | Records |
|---|---|---:|
| Eligible training population | Jan–Dec 2025 | 6,879,484 |
| Reproducible training sample | Jan–Dec 2025 | 1,031,923 |
| Full validation data | Jan–Jun 2026 | 3,402,621 |
| Full held-out test data | Jul–Sep 2026 | 1,769,836 |

The training sample contains approximately 15% of eligible 2025 flights, selected reproducibly by month. **The model was not trained on all 6.88 million eligible 2025 flights.** Both candidate models were evaluated on all eligible validation records; model selection used validation ROC-AUC before the final test evaluation.

### Validation metrics

| Metric | Majority-class baseline | Logistic regression |
|---|---:|---:|
| Accuracy | 0.7788 | 0.7779 |
| Precision | 0.0000 | 0.4477 |
| Recall | 0.0000 | 0.0164 |
| ROC-AUC | 0.5000 | 0.6349 |
| Average precision | 0.2212 | 0.3196 |
| Brier score (lower is better) | 0.1723 | 0.1659 |

Logistic regression was selected because it produced the higher **validation ROC-AUC**, not because it had higher classification accuracy. At the default 0.50 threshold, both models showed limited ability to identify individual delayed arrivals.

### Final held-out test performance

| Metric | Logistic regression |
|---|---:|
| Eligible flights evaluated | 1,769,836 |
| Actual delay rate | 26.1002% |
| Accuracy | 0.7392 |
| Precision | 0.5076 |
| Recall | **0.0311** |
| ROC-AUC | **0.6655** |
| Average precision | 0.3942 |
| Brier score | 0.1818 |

Test confusion matrix at the default 0.50 probability threshold:

| Actual / predicted | Predicted on time | Predicted delayed |
|---|---:|---:|
| Actually on time | 1,293,953 | 13,953 |
| Actually delayed | 447,545 | 14,385 |

At this threshold, the model identifies only **3.11% of delayed arrivals**. Its precision of approximately 50.76% applies only to the small proportion of flights predicted delayed; it does not mean the model correctly detects half of all delayed flights. The dashboard therefore emphasizes **estimated probabilities**, not dependable binary warnings. No alternative classification threshold has been selected or validated for deployment.

The test delay rate differs from the training sample's 22.20% and the validation period's approximately 22.12%, so model performance and calibration may vary across periods. A head-to-head comparison with the original DFW/DEN/SLC model is not population-matched and should not be interpreted as evidence that one model universally outperforms the other.

## Interpretation and limitations

1. **Association is not causation.** Historical weather-delay comparisons do not isolate the effects of weather from seasonality, airport congestion, schedules, route mix, airline operations, and other factors.
2. **Reporting population is selective.** BTS reporting-carrier data do not cover every U.S. flight or airport.
3. **Coverage does not guarantee measurement accuracy.** Weather histories were downloaded for all 362 represented departure airports, but four ambiguous departure timestamps prevent exact hourly matches, and gridded weather may not capture localized airport conditions.
4. **Weather is historical and gridded.** It is not an advance forecast; the deployed predictive model intentionally excludes historical observed weather as a forward-looking predictor.
5. **Predictions are conditional.** They do not estimate cancellation or diversion probabilities and should not be used as operational flight guarantees.
6. **Low recall at 0.50.** The model's default binary classification misses most actual delayed arrivals, even though discrimination and probability scores improve over a majority-class baseline on validation data.
7. **Data are reproducible, not all bundled.** Full BTS and weather records are excluded from the Git repository; acquisition scripts, compact dashboard aggregates, and a clearly synthetic demo are included.

## Sources and reproduction

- [BTS Reporting Carrier On-Time Performance](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ)
- [BTS Pre-Zipped Files](https://transtats.bts.gov/PREZIP/)
- [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
- [Open-Meteo terms and usage limits](https://open-meteo.com/en/terms)
- [Examples and reproduction commands](examples.md)
- [API reference](api.md)
