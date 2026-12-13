
"""Predictive modeling utilities for airline arrival delays."""

import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


CATEGORICAL_FEATURES = [
    "airline",
    "origin",
    "dest",
    "day_of_week",
    "month",
]

NUMERIC_FEATURES = [
    "departure_hour",
]

MODEL_FEATURES = (
    CATEGORICAL_FEATURES + NUMERIC_FEATURES
)



def prepare_model_data(df):
    """Prepare eligible flights for schedule-based delay classification.
    
    Creates model features from flight date and scheduled departure hour.
    Observed weather and post-departure outcomes are not used as predictors.
    The outcome is an arrival delayed at least 15 minutes, conditional on
    an eligible completed arrival.
    
    Parameters
    ----------
    df : pandas.DataFrame
        Cleaned flight records containing flight date, carrier, airports,
        arrival eligibility, arrival-delay indicator, and departure hour.
    
    Returns
    -------
    pandas.DataFrame
        Eligible records with valid flight dates and departure hours,
        string categorical features, numeric departure hour, and integer
        ``delayed`` outcome (0 or 1).
    
    Raises
    ------
    ValueError
        If required columns are absent or no eligible records remain.
    
    Examples
    --------
    >>> from flightdelaytools import clean_flight_data, load_flight_data
    >>> flights = clean_flight_data(load_flight_data("data/airport_data_combined.csv"))
    >>> prepared = prepare_model_data(flights)
    """
    required = {
        "flight_date",
        "airline",
        "origin",
        "dest",
        "eligible_arrival",
        "arrival_delayed_15",
        "departure_hour",
    }

    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            f"Missing required cleaned columns: {sorted(missing)}"
        )

    data = df.loc[df["eligible_arrival"].eq(True)].copy()

    data["flight_date"] = pd.to_datetime(
        data["flight_date"], errors="coerce"
    )
    data["departure_hour"] = pd.to_numeric(
        data["departure_hour"], errors="coerce"
    )

    data = data.loc[
        data["flight_date"].notna()
        & data["departure_hour"].between(0, 23)
    ].copy()

    if data.empty:
        raise ValueError("No eligible flights available")

    data["day_of_week"] = data["flight_date"].dt.day_name()
    data["month"] = data["flight_date"].dt.month.astype(str)
    data["delayed"] = data["arrival_delayed_15"].astype(int)

    for column in CATEGORICAL_FEATURES:
        data[column] = (
            data[column].astype("string")
            .fillna("Unknown")
            .astype(str)
        )

    data["departure_hour"] = data["departure_hour"].astype(float)

    return data


def split_model_data(data):
    """Partition prepared records into fixed chronological periods.
    
    Training uses dates before 2026-01-01; validation uses 2026-01-01
    through 2026-06-30; testing uses 2026-07-01 through 2026-09-30.
    No data from 2026-10-01 onward enter the returned partitions.
    
    Parameters
    ----------
    data : pandas.DataFrame
        Prepared model records with a datetime-compatible ``flight_date``.
    
    Returns
    -------
    tuple of pandas.DataFrame
        Independent ``(train, validation, test)`` subsets.
    
    Raises
    ------
    ValueError
        If any of the three date periods has no eligible records.
    
    Examples
    --------
    >>> train, validation, test = split_model_data(prepared)
    >>> len(train), len(validation), len(test)
    """
    dates = data["flight_date"]

    train = data.loc[
        dates < "2026-01-01"
    ].copy()

    validation = data.loc[
        (dates >= "2026-01-01")
        & (dates < "2026-07-01")
    ].copy()

    test = data.loc[
        (dates >= "2026-07-01")
        & (dates < "2026-10-01")
    ].copy()

    if any(
        subset.empty
        for subset in [train, validation, test]
    ):
        raise ValueError(
            "Training, validation, and test periods "
            "must all contain eligible flights."
        )

    return train, validation, test


def make_preprocessor():
    """Construct categorical and numeric model preprocessing steps.
    
    Categorical features are imputed with ``"Unknown"`` and one-hot
    encoded; departure hour is median-imputed. The returned transformer
    is unfitted and should be fit on training data only.
    
    Returns
    -------
    sklearn.compose.ColumnTransformer
        Unfitted transformer configured for ``MODEL_FEATURES``.
    
    Examples
    --------
    >>> preprocessor = make_preprocessor()
    >>> transformed = preprocessor.fit_transform(train[MODEL_FEATURES])
    """
    categorical = Pipeline([
        (
            "imputer",
            SimpleImputer(
                strategy="constant",
                fill_value="Unknown"
            ),
        ),
        (
            "encoder",
            OneHotEncoder(
                handle_unknown="ignore",
                sparse_output=True
            ),
        ),
    ])

    numerical = Pipeline([
        (
            "imputer",
            SimpleImputer(strategy="median"),
        ),
    ])

    return ColumnTransformer(
        transformers=[
            ("categorical", categorical, CATEGORICAL_FEATURES),
            ("numerical", numerical, NUMERIC_FEATURES),
        ],
        sparse_threshold=0.3,
    )


def train_delay_models(train):
    """Fit a prior-probability baseline and logistic regression classifier.
    
    Both models use schedule-based ``MODEL_FEATURES`` to predict the
    binary ``delayed`` outcome. Logistic regression includes a fitted
    preprocessor; the baseline predicts the training class prior.
    
    Parameters
    ----------
    train : pandas.DataFrame
        Prepared training records containing ``MODEL_FEATURES`` and
        a binary ``delayed`` outcome with both classes represented.
    
    Returns
    -------
    dict of str to sklearn estimator
        Fitted models under ``"Baseline"`` and ``"Logistic Regression"``.
    
    Raises
    ------
    ValueError
        If training outcomes do not include both classes.
    
    Examples
    --------
    >>> models = train_delay_models(train)
    >>> logistic = models["Logistic Regression"]
    """
    X_train = train[MODEL_FEATURES]
    y_train = train["delayed"]

    if y_train.nunique() < 2:
        raise ValueError(
            "Training data must contain both delay classes."
        )

    baseline = DummyClassifier(
        strategy="prior"
    )
    baseline.fit(X_train, y_train)

    logistic = Pipeline([
        ("preprocessor", make_preprocessor()),
        (
            "model",
            LogisticRegression(
                max_iter=1000,
                solver="lbfgs",
            ),
        ),
    ])

    logistic.fit(X_train, y_train)

    return {
        "Baseline": baseline,
        "Logistic Regression": logistic,
    }


def evaluate_delay_model(model, data):
    """Evaluate a fitted arrival-delay binary classifier.
    
    Uses the estimator's default classification threshold for predicted
    labels and its positive-class probabilities for ranking and calibration
    metrics. Undefined ROC AUC and average precision become NaN when the
    evaluation subset contains only one outcome class.
    
    Parameters
    ----------
    model : sklearn estimator
        Fitted binary classifier exposing ``predict`` and ``predict_proba``.
    data : pandas.DataFrame
        Prepared evaluation records containing ``MODEL_FEATURES`` and
        binary ``delayed`` labels.
    
    Returns
    -------
    dict of str to int or float
        Flight count, observed delay percentage, accuracy, precision,
        recall, ROC AUC, average precision, Brier score, and confusion
        matrix counts (true/false positives/negatives).
    
    Examples
    --------
    >>> results = evaluate_delay_model(models["Logistic Regression"], validation)
    >>> print(results["roc_auc"])
    """
    X = data[MODEL_FEATURES]
    y_true = data["delayed"]

    y_pred = model.predict(X)
    probabilities = model.predict_proba(X)[:, 1]

    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    return {
        "flights": len(data),
        "actual_delay_rate_pct": 100 * y_true.mean(),
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(
            y_true, y_pred, zero_division=0
        ),
        "recall": recall_score(
            y_true, y_pred, zero_division=0
        ),
        "roc_auc": (
            roc_auc_score(y_true, probabilities)
            if y_true.nunique() == 2
            else np.nan
        ),
        "average_precision": (
            average_precision_score(y_true, probabilities)
            if y_true.nunique() == 2
            else np.nan
        ),
        "brier_score": brier_score_loss(
            y_true, probabilities
        ),
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
    }
