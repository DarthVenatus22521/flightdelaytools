import pandas as pd
import pytest
from flightdelaytools import clean_flight_data, calculate_delay_rates, filter_flights, summarize_delay_causes

@pytest.fixture
def flights():
    return clean_flight_data(pd.DataFrame({
        "FlightDate": ["2025-01-01"] * 5,
        "Reporting_Airline": ["AA", "AA", "AA", "AA", "DL"],
        "Origin": ["SLC", "SLC", "SLC", "SLC", "DEN"],
        "Dest": ["DFW"] * 5,
        "ArrDelay": [15, 14, None, 30, -8],
        "Cancelled": [0, 0, 1, 0, 0],
        "Diverted": [0, 0, 0, 1, 0],
        "CRSDepTime": [945, 1300, 2400, 1420, 615],
        "CarrierDelay": [15, None, None, None, None],
    }))

def test_delay_rate_excludes_cancelled_diverted(flights):
    slc = calculate_delay_rates(flights, "origin").set_index("origin").loc["SLC"]
    assert slc["flights"] == 4
    assert slc["eligible_arrivals"] == 2
    assert slc["delayed_arrivals"] == 1
    assert slc["delay_rate_pct"] == 50
    assert slc["cancellation_rate_pct"] == 25

def test_departure_hour_and_filter(flights):
    assert flights.loc[2, "departure_hour"] == 0
    assert len(filter_flights(flights, origins="DEN")) == 1

def test_delay_cause(flights):
    result = summarize_delay_causes(flights)
    assert result.loc[result["cause"] == "carrier_delay", "reported_minutes"].iloc[0] == 15

def test_missing_required():
    with pytest.raises(ValueError, match="Missing required"):
        clean_flight_data(pd.DataFrame({"FlightDate": ["2025-01-01"]}))
