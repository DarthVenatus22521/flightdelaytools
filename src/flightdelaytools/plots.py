"""Reusable matplotlib plots. Functions return axes for customization."""
import matplotlib.pyplot as plt
from .core import calculate_delay_rates



def plot_delay_rates(summary, category, ax=None):
    """
    Plot 15+ minute arrival delay rates by category.

    Parameters
    ----------
    summary : pandas.DataFrame
        Output from compare_airports() or compare_airlines().
    category : str
        Column containing airport or airline identifiers.
    ax : matplotlib.axes.Axes, optional
        Existing axes on which to draw the plot.

    Returns
    -------
    matplotlib.axes.Axes
        The completed chart.
    """
    required = {
        category, "delay_rate_pct", "eligible_arrivals"
    }
    missing = required - set(summary.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    summary = summary.sort_values(
        "delay_rate_pct", ascending=False
    )
    if ax is None:
        _, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(
        summary[category],
        summary["delay_rate_pct"]
    )
    for bar, (_, row) in zip(bars, summary.iterrows()):
        rate = row["delay_rate_pct"]
        n = int(row["eligible_arrivals"])
        ax.annotate(
            f"{rate:.1f}%\n(n={n:,})",
            xy=(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height()
            ),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10
        )
    max_rate = summary["delay_rate_pct"].max()
    ax.set_ylim(
        0,
        max(5, max_rate * 1.3)
    )
    ax.set(
        title="Arrival Delay Rate by Airport",
        xlabel="Departure airport",
        ylabel="Delayed arrivals (%)"
    )
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

    return ax



def plot_delay_trends(df, ax=None):
    """Monthly 15+-minute arrival-delay rate over time."""
    summary = calculate_delay_rates(df, "month").sort_values("month")
    if ax is None:
        _, ax = plt.subplots(figsize=(8, 4))
    ax.plot(summary["month"].astype(str), summary["delay_rate_pct"], marker="o")
    ax.set(xlabel="Month", ylabel="Delayed arrivals (%)", title="Monthly Arrival Delay Rate")
    ax.tick_params(axis="x", rotation=45)
    return ax



def plot_delay_heatmap(df, ax=None, min_flights=30):
    """Plot arrival delay rates by weekday and scheduled departure hour.
    Cells with fewer than min_flights eligible arrivals are hidden.
    """
    if "departure_hour" not in df.columns:
        raise ValueError(
            "CRSDepTime is required for departure-hour heatmap"
        )
    if not isinstance(min_flights, int) or min_flights < 1:
        raise ValueError("min_flights must be a positive integer")
    summary = calculate_delay_rates(
        df, ["day_of_week", "departure_hour"]
    )
    summary.loc[
        summary["eligible_arrivals"] < min_flights,
        "delay_rate_pct"
    ] = float("nan")
    order = [
        "Monday", "Tuesday", "Wednesday",
        "Thursday", "Friday", "Saturday", "Sunday"
    ]
    pivot = (
        summary.pivot(
            index="day_of_week",
            columns="departure_hour",
            values="delay_rate_pct"
        )
        .reindex(index=order, columns=range(24))
    )
    if ax is None:
        _, ax = plt.subplots(figsize=(12, 5))
    import numpy as np
    values = np.ma.masked_invalid(
        pivot.to_numpy(dtype=float)
    )
    cmap = plt.get_cmap("viridis").with_extremes(bad="lightgray")
    image = ax.imshow(
        values,
        aspect="auto",
        cmap=cmap,
        vmin=0,
        vmax=100
    )
    ax.set_yticks(
        range(len(pivot.index)),
        labels=pivot.index
    )
    ax.set_xticks(
        range(len(pivot.columns)),
        labels=pivot.columns
    )
    ax.set(
        xlabel="Scheduled departure hour",
        ylabel="Day of week",
        title=(
            "Arrival Delay Rate by Day and Departure Hour "
            f"(n ≥ {min_flights})"
        )
    )
    ax.figure.colorbar(
        image,
        ax=ax,
        label="Delayed arrivals (%)"
    )

    return ax

