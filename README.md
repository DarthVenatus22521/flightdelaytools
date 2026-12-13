# flightdelaytools — Airline Delay Analysis

A small Python package for cleaning and analyzing the US Bureau of Transportation Statistics (BTS) **Reporting Carrier On-Time Performance** dataset.

## Quick start (Windows Git Bash)

```bash
uv sync --extra dev
uv run pytest -q
```

Download CSV data from the official BTS page:  
https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=b0-gvzr&gnoyr_VQ=FGJ

Choose **2025**, a month to start, and the **Reporting Carrier On-Time Performance** table. Select at minimum these columns (BTS site may format labels differently):

`FlightDate`, `Reporting_Airline`, `Origin`, `Dest`, `ArrDelay`, `Cancelled`, `Diverted`

Strongly recommended additional columns:

`CRSDepTime`, `DepDelay`, `CarrierDelay`, `WeatherDelay`, `NASDelay`, `SecurityDelay`, `LateAircraftDelay`

Download the CSV (unzip first if needed) and place it in `data/`. Do **not** commit raw data files to GitHub.

Run:

```bash
uv run python examples/quickstart.py data/your_downloaded_bts_file.csv
```

The script prints airport and airline tables, and saves charts to `outputs/`.

If the BTS download includes different column labels, inspect the file header and adapt the `ALIASES` dictionary in `src/flightdelaytools/core.py`.

## Methods

- An arrival is **delayed** when the BTS arrival delay value is **at least 15 minutes**.
- Delay-rate denominator is completed, non-diverted flights with a valid arrival delay value.
- Cancellation rate is calculated separately, over all rows within the group.
- Airport comparisons use **departure airport** (`Origin`) and the **reporting carrier**, not marketing airline.
- Average arrival delay includes early arrivals (negative minutes), among eligible flights.
- Delay-cause minutes are *reported* category totals. Missing cause entries are not equivalent to zero and the categories do not establish causation.
- Descriptive comparisons do not adjust for route mix, schedules, weather, or differences in sample size.

## Project structure

```text
src/flightdelaytools/core.py   import, cleaning, filtering, summaries
src/flightdelaytools/plots.py  reusable matplotlib visualizations
tests/test_core.py             automated tests
examples/quickstart.py        example analysis (requires genuine BTS CSV)
data/                         place downloaded files here
outputs/                      generated plots (not committed)
```

## Next steps

1. Run the tests and download **January 2025** data with the above columns.
2. Analyze SLC, DEN, DFW; confirm number of flights per group.
3. Expand the date range only after the first month works.
4. Add package documentation and more tests; review visualization labels and rates.

This repository **does not include any made-up flight data or generated findings**.

## Documentation

Full documentation, examples, and API reference:

https://darthvenatus22521.github.io/flightdelaytools/
