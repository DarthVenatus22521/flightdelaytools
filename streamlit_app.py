
"""Interactive dashboard for FlightDelayTools."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from flightdelaytools import clean_flight_data, compare_airports


st.set_page_config(
    page_title="FlightDelayTools Explorer",
    page_icon="✈️",
    layout="wide",
)

# All paths are relative to the repository, not the launching terminal.
ROOT = Path(__file__).resolve().parent
REAL_DATA_PATH = ROOT / "data/processed/flight_weather_merged.parquet"
DEMO_DATA_PATH = ROOT / "examples/data/demo_flight_weather.parquet"
MODEL_PATH = ROOT / "model.joblib"

available_datasets = {}
if REAL_DATA_PATH.is_file():
    available_datasets["Real BTS + weather data"] = REAL_DATA_PATH
if DEMO_DATA_PATH.is_file():
    available_datasets["Synthetic demonstration data"] = DEMO_DATA_PATH

if not available_datasets:
    st.error("No dataset available. Generate the synthetic dataset first.")
    st.stop()

with st.sidebar:
    selected_source = st.selectbox(
        "Dataset", options=list(available_datasets), key="data_source"
    )

DATA_PATH = available_datasets[selected_source]
IS_DEMO = selected_source == "Synthetic demonstration data"

if IS_DEMO:
    st.warning(
        "SYNTHETIC DEMONSTRATION: All displayed flight and weather records "
        "are artificial. Summary statistics do not reflect actual airline performance."
    )


@st.cache_data(show_spinner="Loading flight and weather data...")
def load_dashboard_data(path):
    """Load and prepare the custom flight-weather dataset."""

    raw = pd.read_parquet(path)

    # The merge script adds flight_date while retaining
    # the original BTS FlightDate field.
    # Verify the columns agree before removing the extra one.
    if "FlightDate" in raw.columns and "flight_date" in raw.columns:
        original_dates = pd.to_datetime(
            raw["FlightDate"],
            errors="coerce",
            format="mixed",
        )

        merged_dates = pd.to_datetime(
            raw["flight_date"],
            errors="coerce",
            format="mixed",
        )

        if not original_dates.equals(merged_dates):
            raise ValueError(
                "FlightDate and flight_date contain conflicting values."
            )

        raw = raw.drop(columns=["flight_date"])

    # Apply the package's normal BTS cleaning procedure.
    df = clean_flight_data(raw)

    # Create dashboard-specific fields.
    df["month_period"] = (
        df["flight_date"].dt.to_period("M").astype(str)
    )

    df["delayed_flag"] = (
        df["arrival_delayed_15"].fillna(False).astype(bool)
    )

    df["eligible_flag"] = (
        df["eligible_arrival"].fillna(False).astype(bool)
    )

    return df


@st.cache_resource
def load_prediction_model(path):
    # Only load models created and saved by this project.
    return joblib.load(path)


def show_historical(df):
    st.subheader("Historical Flight Performance")

    eligible = df.loc[df["eligible_flag"]].copy()

    airport_summary = compare_airports(df)

    st.dataframe(
        airport_summary[
            ["origin", "flights", "eligible_arrivals",
             "delay_rate_pct", "cancellation_rate_pct"]
        ].round(2),
        hide_index=True,
        width="stretch",
    )

    monthly = (
        eligible.groupby(["month_period", "origin"])
        ["delayed_flag"]
        .agg(["sum", "count"])
        .reset_index()
    )
    monthly["delay_rate_pct"] = (
        100 * monthly["sum"] / monthly["count"]
    )

    trends = monthly.pivot(
        index="month_period",
        columns="origin",
        values="delay_rate_pct",
    )

    st.line_chart(trends)

    st.caption(
        "Monthly percentages use completed eligible arrivals. "
        "Cancellations and diversions are excluded."
    )


def show_weather(df):
    st.subheader("Weather and Flight Delays")

    eligible = df.loc[df["eligible_flag"]].copy()

    eligible["precipitation_group"] = np.where(
        eligible["precipitation"] > 0,
        "Precipitation",
        "No precipitation",
    )

    summary = (
        eligible.groupby(["origin", "precipitation_group"])
        ["delayed_flag"]
        .agg(["sum", "count"])
        .reset_index()
    )

    summary["delay_rate_pct"] = (
        100 * summary["sum"] / summary["count"]
    )

    st.dataframe(
        summary.round(2),
        hide_index=True,
        width="stretch",
    )

    chart = summary.pivot(
        index="origin",
        columns="precipitation_group",
        values="delay_rate_pct",
    )

    st.bar_chart(chart)

    st.caption(
        "These are descriptive associations, not estimates "
        "of the causal effect of weather. Weather values "
        "represent historical hourly conditions near airports."
    )


def show_cancellations(df):
    st.subheader("Cancellations and Reported Causes")

    summary = (
        df.groupby("origin")
        .agg(
            flights=("origin", "size"),
            cancellations=("cancelled", "sum"),
            diversions=("diverted", "sum"),
        )
        .reset_index()
    )

    summary["cancellation_rate_pct"] = (
        100 * summary["cancellations"] / summary["flights"]
    )

    st.dataframe(
        summary.round(2),
        hide_index=True,
        width="stretch",
    )

    st.bar_chart(
        summary.set_index("origin")["cancellation_rate_pct"]
    )

    if "cancellationcode" in df.columns:
        codes = {
            "A": "Carrier",
            "B": "Weather",
            "C": "National Airspace System",
            "D": "Security",
        }

        cancelled = df.loc[df["cancelled"].eq(1)].copy()
        cancelled["reason"] = (
            cancelled["cancellationcode"]
            .map(codes)
            .fillna("Unknown or not reported")
        )

        st.write("Reported cancellation reasons")
        st.dataframe(
            cancelled.groupby(["origin", "reason"])
            .size()
            .rename("flights")
            .reset_index(),
            hide_index=True,
            width="stretch",
        )
    else:
        st.info(
            "Cancellation-reason codes were not included "
            "in the current BTS extract. Cancellation counts "
            "are available, but exact causes cannot be reported."
        )


def show_predictions(df):
    st.subheader("Flight Delay Prediction")

    if not MODEL_PATH.exists():
        st.warning(
            "The trained model is not available in this installation. "
            "See the project README for the model training workflow."
        )
        return

    # Serialized joblib models must be created by a trusted source.
    model = load_prediction_model(str(MODEL_PATH))

    if IS_DEMO:
        st.caption(
            "The probability model was trained on real BTS records. "
            "The route and airline options shown here come from synthetic demo data."
        )

    origin = st.selectbox(
        "Departure airport",
        sorted(df["origin"].dropna().unique()),
    )

    destinations = sorted(
        df.loc[df["origin"].eq(origin), "dest"]
        .dropna()
        .unique()
    )

    destination = st.selectbox(
        "Destination airport",
        destinations,
    )

    airlines = sorted(
        df.loc[
            df["origin"].eq(origin) & df["dest"].eq(destination),
            "airline",
        ].dropna().unique()
    )

    airline = st.selectbox("Airline", airlines)

    date = st.date_input("Scheduled departure date")
    hour = st.slider("Scheduled departure hour", 0, 23, 12)

    if st.button("Estimate delay probability", type="primary"):
        flight = pd.DataFrame([{
            "airline": str(airline),
            "origin": str(origin),
            "dest": str(destination),
            "day_of_week": pd.Timestamp(date).day_name(),
            "month": str(date.month),
            "departure_hour": float(hour),
        }])

        try:
            probability = model.predict_proba(flight)[0, 1]
        except (ValueError, KeyError) as exc:
            st.error(f"Prediction input could not be processed: {exc}")
            return

        st.metric(
            "Estimated arrival-delay probability",
            f"{probability:.1%}",
        )

        st.caption(
            "Estimated risk of arriving at least 15 minutes late, "
            "conditional on the flight operating and having a "
            "recorded arrival. This model uses schedule and route "
            "information, not real-time forecasts or disruptions. "
            "Predictions outside the study period are extrapolations."
        )


if not DATA_PATH.exists():
    st.error(
        "Custom dataset not found. Run "
        "`uv run python examples/merge_flight_weather.py` first."
    )
    st.stop()

df = load_dashboard_data(str(DATA_PATH))

st.title("✈️ FlightDelayTools Explorer")
st.write(
    "U.S. airline performance, historical airport weather, "
    "and flight-delay prediction."
)

with st.sidebar:
    st.header("Filters")

    airports = st.multiselect(
        "Departure airports",
        sorted(df["origin"].dropna().unique()),
        default=sorted(df["origin"].dropna().unique()),
    )

    months = sorted(df["month_period"].dropna().unique())

    chosen_months = st.select_slider(
        "Analysis period",
        options=months,
        value=(months[0], months[-1]),
    )

filtered = df.loc[
    df["origin"].isin(airports)
    & df["month_period"].between(
        chosen_months[0], chosen_months[1]
    )
].copy()

if filtered.empty:
    st.warning("No flights match these filters.")
    st.stop()

eligible = filtered.loc[filtered["eligible_flag"]]

m1, m2, m3, m4 = st.columns(4)

m1.metric("Flights", f"{len(filtered):,}")
m2.metric(
    "Arrival delay rate",
    f"{eligible['delayed_flag'].mean():.1%}"
    if len(eligible) else "N/A",
)
m3.metric(
    "Cancellation rate",
    f"{filtered['cancelled'].mean():.1%}",
)
m4.metric("Eligible arrivals", f"{len(eligible):,}")

tab1, tab2, tab3, tab4 = st.tabs([
    "Historical Trends",
    "Weather Analysis",
    "Cancellations",
    "Predictions",
])

with tab1:
    show_historical(filtered)

with tab2:
    show_weather(filtered)

with tab3:
    show_cancellations(filtered)

with tab4:
    show_predictions(df)
