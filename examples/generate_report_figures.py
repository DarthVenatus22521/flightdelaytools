"""Build nationwide exploratory charts and insert verified findings into report.

Run from the repository root after updating the three summary Parquet files:
    uv run python examples/generate_report_figures.py

This intentionally reads compact real-data summaries rather than raw BTS records.
"""
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples" / "data"
OUT = ROOT / "docs" / "assets"
REPORT = ROOT / "docs" / "technical_report.md"
START = "<!-- BEGIN AUTO EDA -->"
END = "<!-- END AUTO EDA -->"
N_FLIGHTS = 12_300_617


def ratio(num, den):
    """Return the percent represented by a numerator and positive denominator."""
    return 100 * num / den if den else float("nan")


def main():
    """Validate summaries, save graphics, and update report statements."""
    OUT.mkdir(parents=True, exist_ok=True)
    source_files = {
        "airline": DATA / "nationwide_airport_airline_month.parquet",
        "hour": DATA / "nationwide_airport_hour_month.parquet",
        "weather": DATA / "nationwide_airport_weather_month.parquet",
    }
    tables = {key: pd.read_parquet(path) for key, path in source_files.items()}
    for name, df in tables.items():
        assert int(df["flights"].sum()) == N_FLIGHTS, f"Incorrect {name} flight total"

    airline = tables["airline"]
    monthly = airline.groupby("month", as_index=False)[["eligible_arrivals", "delayed_arrivals"]].sum()
    monthly = monthly.sort_values("month")
    monthly["rate"] = 100 * monthly["delayed_arrivals"] / monthly["eligible_arrivals"]
    fig, ax = plt.subplots(figsize=(10.5, 4.6))
    ax.plot(monthly["month"], monthly["rate"], marker="o", linewidth=2)
    ax.set(title="Nationwide arrival delay rate by month", ylabel="Delayed eligible arrivals (%)", xlabel="Month")
    ax.tick_params(axis="x", labelrotation=65)
    ax.grid(axis="y", alpha=.25)
    fig.tight_layout()
    fig.savefig(OUT / "nationwide_monthly_delay.png", dpi=170)
    plt.close(fig)

    airports = airline.groupby("Origin", as_index=False)[["flights", "eligible_arrivals", "delayed_arrivals"]].sum()
    top = airports.nlargest(15, "flights").copy()
    top["rate"] = 100 * top["delayed_arrivals"] / top["eligible_arrivals"]
    top = top.sort_values("rate")
    fig, ax = plt.subplots(figsize=(9, 6.2))
    ax.barh(top["Origin"], top["rate"])
    ax.set(title="Arrival delay rates at 15 busiest departure airports", xlabel="Delayed eligible arrivals (%)", ylabel="Departure airport")
    ax.grid(axis="x", alpha=.2)
    fig.tight_layout()
    fig.savefig(OUT / "nationwide_busiest_airports.png", dpi=170)
    plt.close(fig)

    weather = tables["weather"]
    groups = weather[weather["weather_condition"].isin(["Dry", "Precipitation"])].groupby("weather_condition")[["eligible_arrivals", "delayed_arrivals"]].sum()
    if not {"Dry", "Precipitation"}.issubset(groups.index):
        raise ValueError("Dry and Precipitation groups must both be present")
    groups["rate"] = 100 * groups["delayed_arrivals"] / groups["eligible_arrivals"]
    fig, ax = plt.subplots(figsize=(7, 4.7))
    ax.bar(groups.index, groups["rate"])
    ax.set(title="Observed precipitation and arrival delays", ylabel="Delayed eligible arrivals (%)", xlabel="Historical airport-hour condition")
    ax.grid(axis="y", alpha=.2)
    fig.tight_layout()
    fig.savefig(OUT / "nationwide_precipitation.png", dpi=170)
    plt.close(fig)

    highest = monthly.loc[monthly["rate"].idxmax()]
    lowest = monthly.loc[monthly["rate"].idxmin()]
    highest_airport = top.loc[top["rate"].idxmax()]
    lowest_airport = top.loc[top["rate"].idxmin()]
    dry, wet = groups.loc["Dry"], groups.loc["Precipitation"]
    match_count = int(weather["weather_matched_flights"].sum())
    if match_count != 12_300_613:
        raise AssertionError(f"Expected final weather match count 12,300,613; got {match_count:,}. Regenerate summaries first.")

    snippet = f"""### Monthly patterns

![Nationwide monthly arrival delay rates](assets/nationwide_monthly_delay.png)

*Figure 3. Monthly nationwide arrival-delay percentages, January 2025–September 2026; rates use eligible arrivals as their denominator.*

The highest observed monthly delay rate was **{highest['rate']:.2f}% in {highest['month']}**, while the lowest was **{lowest['rate']:.2f}% in {lowest['month']}**. Monthly variation is descriptive; the figure does not isolate the effect of season from changes in carriers, schedules, or weather.

### Differences among busy departure airports

![Arrival delay rates at the 15 busiest airports](assets/nationwide_busiest_airports.png)

*Figure 4. The 15 airports with the most BTS departure records; arrival-delay rates use eligible arrivals.*

Among the 15 busiest departure airports, **{highest_airport['Origin']}** had the highest arrival delay rate (**{highest_airport['rate']:.2f}%**) and **{lowest_airport['Origin']}** the lowest (**{lowest_airport['rate']:.2f}%**). This comparison describes the observed flight mix, not a controlled comparison of airport operational quality.

### Historical precipitation and arrival delays

![Dry versus precipitation arrival delays](assets/nationwide_precipitation.png)

*Figure 5. Arrival-delay rates grouped by whether the matched departure-airport weather hour reported precipitation above zero.*

The arrival-delay rate was **{wet['rate']:.2f}%** for eligible arrivals associated with a precipitation hour (**n = {int(wet['eligible_arrivals']):,}**) and **{dry['rate']:.2f}%** for eligible arrivals associated with a dry hour (**n = {int(dry['eligible_arrivals']):,}**). These rates are **unadjusted associations**, not a causal effect estimate.
"""
    text = REPORT.read_text(encoding="utf-8")
    if START not in text or END not in text:
        raise ValueError("Report marker section missing")
    before, tail = text.split(START, 1)
    _, after = tail.split(END, 1)
    REPORT.write_text(before + START + "\n" + snippet + END + after, encoding="utf-8")
    print("Generated three nationwide exploratory charts and updated report:")
    print(" - docs/assets/nationwide_monthly_delay.png")
    print(" - docs/assets/nationwide_busiest_airports.png")
    print(" - docs/assets/nationwide_precipitation.png")
    print(f" - docs/technical_report.md | weather-matched flights {match_count:,}")
    print(f"Monthly range: {lowest['month']} {lowest['rate']:.2f}% to {highest['month']} {highest['rate']:.2f}%")
    print(f"Dry rate: {dry['rate']:.2f}% | Precipitation rate: {wet['rate']:.2f}%")


if __name__ == "__main__":
    main()
