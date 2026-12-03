
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest
import numpy as np

from flightdelaytools import (
    clean_flight_data,
    plot_delay_heatmap,
)


@pytest.fixture
def example_flights():
    return clean_flight_data(pd.DataFrame({
        "FlightDate": ["2026-01-02"] * 3,
        "Reporting_Airline": ["AA"] * 3,
        "Origin": ["DFW"] * 3,
        "Dest": ["SLC"] * 3,
        "ArrDelay": [66, 20, 0],
        "Cancelled": [0, 0, 0],
        "Diverted": [0, 0, 0],
        "CRSDepTime": [400, 800, 800],
    }))


def test_heatmap_returns_axes(example_flights):
    ax = plot_delay_heatmap(
        example_flights,
        min_flights=1
    )
    assert ax is not None
    assert len(ax.images) == 1
    plt.close(ax.figure)


def test_small_sample_is_hidden(example_flights):
    ax = plot_delay_heatmap(
        example_flights,
        min_flights=2
    )

    values = ax.images[0].get_array()

    # Friday is row 4; 4 AM is column 4.
    assert np.ma.getmaskarray(values)[4, 4]

    # Two eligible Friday flights at 8 AM: one late.
    assert values[4, 8] == pytest.approx(50.0)

    plt.close(ax.figure)


def test_invalid_minimum(example_flights):
    with pytest.raises(ValueError, match="positive integer"):
        plot_delay_heatmap(
            example_flights,
            min_flights=0
        )
