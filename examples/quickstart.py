"""Run: python examples/quickstart.py data/your_downloaded_bts_file.csv"""
import sys
from pathlib import Path
import matplotlib.pyplot as plt
from flightdelaytools import (load_flight_data, clean_flight_data, filter_flights,
                              compare_airports, compare_airlines, plot_delay_rates,
                              plot_delay_trends, plot_delay_heatmap)

if len(sys.argv) != 2:
    raise SystemExit("Usage: python examples/quickstart.py data/your_downloaded_bts_file.csv")

flights = clean_flight_data(load_flight_data(sys.argv[1]))
selected = filter_flights(flights, origins=["SLC", "DEN", "DFW"])
if selected.empty:
    raise SystemExit("No departures from SLC, DEN, or DFW found in this file.")

print("\nAirport comparison:\n", compare_airports(selected).to_string(index=False))
print("\nAirline comparison:\n", compare_airlines(selected).to_string(index=False))
output = Path("outputs")
output.mkdir(exist_ok=True)
plots = [("airport_rates.png", lambda: plot_delay_rates(selected)),
         ("monthly_trend.png", lambda: plot_delay_trends(selected))]
if "departure_hour" in selected:
    plots.append(("day_hour_heatmap.png", lambda: plot_delay_heatmap(selected)))
for name, make_plot in plots:
    make_plot()
    plt.tight_layout()
    plt.savefig(output / name, dpi=150)
    plt.close()
print("\nSaved plots to outputs/")
