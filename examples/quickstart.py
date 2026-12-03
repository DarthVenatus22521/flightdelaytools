
"""Run: uv run python examples/quickstart.py data/airport_data.csv"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt

from flightdelaytools import (
    load_flight_data,
    clean_flight_data,
    filter_flights,
    compare_airports,
    compare_airlines,
    plot_delay_rates,
    plot_delay_trends,
    plot_delay_heatmap,
)


# --------------------------------------------------
# 1. Validate command-line arguments
# --------------------------------------------------
if len(sys.argv) != 2:
    raise SystemExit(
        "Usage: uv run python examples/quickstart.py "
        "data/your_downloaded_bts_file.csv"
    )


# --------------------------------------------------
# 2. Load and clean flight data
# --------------------------------------------------
flights = clean_flight_data(
    load_flight_data(sys.argv[1])
)

selected = filter_flights(
    flights,
    origins=["SLC", "DEN", "DFW"]
)

if selected.empty:
    raise SystemExit(
        "No departures from SLC, DEN, or DFW found in this file."
    )


# --------------------------------------------------
# 3. Calculate airport and airline comparisons
# --------------------------------------------------
airport_summary = compare_airports(selected)
airline_summary = compare_airlines(selected)

print(
    "\nAirport comparison:\n",
    airport_summary.to_string(index=False)
)

print(
    "\nAirline comparison:\n",
    airline_summary.to_string(index=False)
)


# --------------------------------------------------
# 4. Create output directory
# --------------------------------------------------
output = Path("outputs")
output.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------
# 5. Generate visualizations
# --------------------------------------------------
plots = [
    (
        "airport_rates.png",
        lambda: plot_delay_rates(
            airport_summary,
            "origin"
        )
    ),
    (
        "monthly_trend.png",
        lambda: plot_delay_trends(selected)
    ),
]

if "departure_hour" in selected.columns:
    plots.append(
        (
            "day_hour_heatmap.png",
            lambda: plot_delay_heatmap(selected)
        )
    )


# --------------------------------------------------
# 6. Save each visualization
# --------------------------------------------------
for filename, make_plot in plots:
    ax = make_plot()

    ax.figure.tight_layout()
    ax.figure.savefig(
        output / filename,
        dpi=150,
        bbox_inches="tight"
    )

    plt.close(ax.figure)

    print(f"Saved: {output / filename}")


print("\nAnalysis completed successfully!")
