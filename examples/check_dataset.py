
"""Validate the combined flight dataset."""

import pandas as pd

from flightdelaytools import (
    load_flight_data,
    clean_flight_data,
    calculate_delay_rates,
)


PATH = "data/airport_data_combined.csv"

df = clean_flight_data(load_flight_data(PATH))

print("\nDATASET OVERVIEW")
print("-" * 50)

print(f"Total records: {len(df):,}")
print("First date:", df["flight_date"].min())
print("Last date:", df["flight_date"].max())

print("\nMONTHLY FLIGHT COUNTS")

monthly_counts = (
    df.groupby(df["flight_date"].dt.to_period("M"))
    .size()
)

print(monthly_counts.to_string())

print("\nMISSING VALUES")

columns = [
    "flight_date",
    "airline",
    "origin",
    "dest",
    "arrival_delay_minutes",
    "departure_hour",
]

for col in columns:
    if col in df.columns:
        print(
            f"{col}: {df[col].isna().sum():,}"
        )

print("\nDELAY CLASS DISTRIBUTION")

summary = calculate_delay_rates(df)

print(summary.to_string(index=False))

print("\nCANCELLATION AND DIVERSION COUNTS")

if "cancelled" in df.columns:
    print("Cancelled:", int(df["cancelled"].sum()))

if "diverted" in df.columns:
    print("Diverted:", int(df["diverted"].sum()))

print("\nVALIDATION COMPLETE")
