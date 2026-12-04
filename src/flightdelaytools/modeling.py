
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
    """Prepare eligible flights for predeparture delay prediction."""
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
    """Split flights chronologically into train, validation, test."""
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
    """Create preprocessing steps fitted only on training data."""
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
    """Fit majority-class baseline and logistic regression."""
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
    """Evaluate a fitted binary classifier."""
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
