
"""Train and evaluate predeparture airline delay models.

Three-airport study:
    uv run python examples/predict_delays.py

Nationwide study:
    uv run python examples/predict_delays.py --nationwide

Nationwide training uses a reproducible sample of the
2025 eligible flights. Validation and testing evaluate
all eligible records in their respective periods.
"""

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)

from flightdelaytools import load_flight_data, clean_flight_data
from flightdelaytools.modeling import (
    MODEL_FEATURES,
    prepare_model_data,
    split_model_data,
    train_delay_models,
    evaluate_delay_model,
)


ORIGINAL_DATA = Path("data/airport_data_combined.csv")
NATIONWIDE_DATA = Path("data/nationwide/monthly")

ORIGINAL_OUTPUT = Path("outputs/modeling")
NATIONWIDE_OUTPUT = Path("outputs/modeling/nationwide")

SEED = 386

# Approximately 15% of eligible 2025 flights.
# Adjustable from the command line.
DEFAULT_TRAIN_FRACTION = 0.15

# Only columns needed for the schedule-based model.
REQUIRED_BTS_COLUMNS = [
    "FlightDate",
    "Reporting_Airline",
    "Origin",
    "Dest",
    "CRSDepTime",
    "ArrDelay",
    "Cancelled",
    "Diverted",
]


def save_results(models, validation_results, test_metrics,
                 best_name, output_dir):
    """Save model-comparison results and selected model.
    
    Parameters
    ----------
    models : dict[str, object]
        Fitted candidate prediction models keyed by model name.
    validation_results : pandas.DataFrame
        Validation metrics for all candidate models.
    test_metrics : dict[str, object]
        Held-out test evaluation results for the selected model.
    best_name : str
        Selected model name, chosen using validation ROC-AUC.
    output_dir : str or pathlib.Path
        Directory for model and evaluation outputs.
    
    Returns
    -------
    None
        Writes CSV evaluation reports and a fitted model to disk.
    
    Examples
    --------
    >>> save_results(models, validation_results, test_metrics, "Logistic Regression", output_dir)"""
    output_dir.mkdir(parents=True, exist_ok=True)

    validation_results.to_csv(
        output_dir / "validation_results.csv",
        index=False,
    )

    pd.DataFrame([
        {"model": best_name, **test_metrics}
    ]).to_csv(
        output_dir / "test_results.csv",
        index=False,
    )

    joblib.dump(
        models[best_name],
        output_dir / "best_delay_model.joblib",
    )

    print(f"\nSaved results and model to {output_dir}")


def print_split(name, data):
    """Print the size and delay rate of a modeling subset.
    
    Parameters
    ----------
    name : str
        Display label for the dataset split being reported.
    data : pandas.DataFrame
        Cleaned observations in the requested modeling subset.
    
    Returns
    -------
    None
        Prints the modeling subset size and observed delay rate.
    
    Examples
    --------
    >>> print_split("Training", train)"""
    print(
        f"{name}: {len(data):,} flights "
        f"({data['delayed'].mean():.2%} delayed)"
    )


def run_original():
    """Run the original three-airport modeling analysis.
    
    Returns
    -------
    None
        Performs the described workflow for its side effects.
    
    Examples
    --------
    Run from a Python session::
    
            run_original()"""
    print("\nTHREE-AIRPORT MODELING")

    flights = clean_flight_data(
        load_flight_data(ORIGINAL_DATA)
    )

    data = prepare_model_data(flights)
    train, validation, test = split_model_data(data)

    print_split("Training", train)
    print_split("Validation", validation)
    print_split("Testing", test)

    models = train_delay_models(train)

    rows = []
    for name, model in models.items():
        rows.append({
            "model": name,
            **evaluate_delay_model(model, validation),
        })

    validation_results = pd.DataFrame(rows)

    best_name = validation_results.sort_values(
        "roc_auc", ascending=False
    ).iloc[0]["model"]

    best_model = models[best_name]
    test_metrics = evaluate_delay_model(best_model, test)

    print("\nVALIDATION RESULTS")
    print(
        validation_results[
            ["model", "accuracy", "precision",
             "recall", "roc_auc", "average_precision",
             "brier_score"]
        ].round(4).to_string(index=False)
    )

    print(f"\nSelected model: {best_name}")
    print("\nFINAL TEST RESULTS")

    for key, value in test_metrics.items():
        print(f"{key}: {value}")

    save_results(
        models, validation_results, test_metrics,
        best_name, ORIGINAL_OUTPUT,
    )


def monthly_files():
    """Return the validated nationwide monthly file list.
    
    Returns
    -------
    list[pathlib.Path]
        Chronologically sorted nationwide BTS monthly Parquet files.
    
    Examples
    --------
    >>> files = monthly_files()"""
    files = sorted(NATIONWIDE_DATA.glob("20??_??.parquet"))

    if len(files) != 21:
        raise ValueError(
            f"Expected 21 nationwide monthly files, "
            f"found {len(files)}."
        )

    expected = {
        f"{year}_{month:02d}"
        for year, months in [(2025, range(1, 13)),
                             (2026, range(1, 10))]
        for month in months
    }

    actual = {path.stem for path in files}

    if actual != expected:
        raise ValueError(
            f"Unexpected nationwide periods: "
            f"missing={sorted(expected - actual)}, "
            f"extra={sorted(actual - expected)}"
        )

    return files


def load_model_month(path):
    """Load only the required BTS fields for one month.
    
    Parameters
    ----------
    path : str or pathlib.Path
        Path to the input data file or trusted model artifact.
    
    Returns
    -------
    pandas.DataFrame
        Cleaned eligible modeling observations for the selected month.
    
    Examples
    --------
    >>> prepared = load_model_month(month_path)"""
    raw = pd.read_parquet(
        path,
        columns=REQUIRED_BTS_COLUMNS,
    )

    cleaned = clean_flight_data(raw)
    return prepare_model_data(cleaned)


def train_nationwide(files, train_fraction):
    """Sample eligible 2025 flights and fit both models.
    
    Parameters
    ----------
    files : list[pathlib.Path]
        Monthly nationwide BTS Parquet file paths.
    train_fraction : float
        Fraction of eligible 2025 observations randomly sampled for training.
    
    Returns
    -------
    tuple[dict[str, object], int, int]
        Fitted models, count of eligible training flights, and sampled training count.
    
    Examples
    --------
    >>> fitted_models, eligible, sampled = train_nationwide(files, 0.15)"""
    if not 0 < train_fraction <= 1:
        raise ValueError(
            "Training fraction must be between 0 and 1."
        )

    samples = []
    eligible_total = 0

    print("\nLOADING NATIONWIDE TRAINING DATA")

    for path in files:
        if not path.stem.startswith("2025_"):
            continue

        data = load_model_month(path)
        eligible_total += len(data)

        sample = data.sample(
            frac=train_fraction,
            random_state=SEED + int(path.stem[-2:]),
        )

        # Retain only modeling fields and labels.
        sample = sample[
            MODEL_FEATURES + ["delayed"]
        ].copy()

        samples.append(sample)

        print(
            f"  {path.stem}: {len(data):,} eligible, "
            f"{len(sample):,} sampled"
        )

    train = pd.concat(samples, ignore_index=True)
    del samples

    if train.empty:
        raise ValueError("Training sample is empty.")

    print("\nTRAINING SUMMARY")
    print(f"Total eligible 2025 flights: {eligible_total:,}")
    print(f"Sampled training flights: {len(train):,}")
    print(f"Training delay rate: {train['delayed'].mean():.2%}")

    print("\nFitting baseline and logistic regression...")
    models = train_delay_models(train)

    return models, eligible_total, len(train)


def evaluate_nationwide(model, files, period):
    """Evaluate a model on all eligible flights in a period.
    
    Parameters
    ----------
    model : object
        Previously fitted classification pipeline.
    files : list[pathlib.Path]
        Monthly nationwide BTS Parquet file paths.
    period : str
        Evaluation period: "validation" or "test".
    
    Returns
    -------
    dict[str, int | float]
        Full-period classification metrics and confusion-matrix counts.
    
    Examples
    --------
    >>> metrics = evaluate_nationwide(model, files, "validation")"""
    if period == "validation":
        selected = [
            path for path in files
            if "2026_01" <= path.stem <= "2026_06"
        ]
    elif period == "test":
        selected = [
            path for path in files
            if "2026_07" <= path.stem <= "2026_09"
        ]
    else:
        raise ValueError(f"Unknown evaluation period: {period}")

    all_true = []
    all_pred = []
    all_prob = []

    print(f"\nEvaluating {period} period...")

    for path in selected:
        data = load_model_month(path)

        X = data[MODEL_FEATURES]
        y = data["delayed"].to_numpy(dtype=np.int8)

        probabilities = model.predict_proba(X)[:, 1]
        predictions = model.predict(X)

        all_true.append(y)
        all_pred.append(predictions.astype(np.int8))
        all_prob.append(probabilities)

        print(f"  {path.stem}: {len(data):,} eligible flights")

        del data, X

    y_true = np.concatenate(all_true)
    y_pred = np.concatenate(all_pred)
    y_prob = np.concatenate(all_prob)

    del all_true, all_pred, all_prob

    tn, fp, fn, tp = confusion_matrix(
        y_true, y_pred, labels=[0, 1]
    ).ravel()

    both_classes = len(np.unique(y_true)) == 2

    return {
        "flights": len(y_true),
        "actual_delay_rate_pct": float(100 * y_true.mean()),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(
            y_true, y_pred, zero_division=0
        )),
        "recall": float(recall_score(
            y_true, y_pred, zero_division=0
        )),
        "roc_auc": (
            float(roc_auc_score(y_true, y_prob))
            if both_classes else np.nan
        ),
        "average_precision": (
            float(average_precision_score(y_true, y_prob))
            if both_classes else np.nan
        ),
        "brier_score": float(
            brier_score_loss(y_true, y_prob)
        ),
        "true_negative": int(tn),
        "false_positive": int(fp),
        "false_negative": int(fn),
        "true_positive": int(tp),
    }


def run_nationwide(train_fraction):
    """Train nationwide models and evaluate chronologically.
    
    Parameters
    ----------
    train_fraction : float
        Fraction of eligible 2025 observations randomly sampled for training.
    
    Returns
    -------
    None
        Performs the described workflow for its side effects.
    
    Examples
    --------
    After preparing the required input objects::
    
            run_nationwide(train_fraction)"""
    print("\nNATIONWIDE FLIGHT DELAY MODELING")
    print("=" * 55)

    files = monthly_files()

    models, eligible_training, sampled_training = (
        train_nationwide(files, train_fraction)
    )

    validation_rows = []

    for name, model in models.items():
        metrics = evaluate_nationwide(
            model, files, "validation"
        )
        validation_rows.append({
            "model": name,
            **metrics,
        })

    validation_results = pd.DataFrame(validation_rows)

    print("\nVALIDATION RESULTS")
    print(
        validation_results[
            ["model", "flights", "accuracy", "precision",
             "recall", "roc_auc", "average_precision",
             "brier_score"]
        ].round(4).to_string(index=False)
    )

    best_name = validation_results.sort_values(
        "roc_auc", ascending=False
    ).iloc[0]["model"]

    print(f"\nSelected model: {best_name}")

    test_metrics = evaluate_nationwide(
        models[best_name], files, "test"
    )

    print("\nFINAL HELD-OUT TEST RESULTS")
    print("-" * 55)

    for key, value in test_metrics.items():
        if isinstance(value, float):
            print(f"{key}: {value:.4f}")
        else:
            print(f"{key}: {value:,}")

    save_results(
        models,
        validation_results,
        test_metrics,
        best_name,
        NATIONWIDE_OUTPUT,
    )

    # Record the sampling design separately from
    # predictive performance.
    pd.DataFrame([{
        "training_period": "2025-01 through 2025-12",
        "validation_period": "2026-01 through 2026-06",
        "test_period": "2026-07 through 2026-09",
        "training_fraction_requested": train_fraction,
        "eligible_training_flights": eligible_training,
        "sampled_training_flights": sampled_training,
        "selected_model": best_name,
        "random_seed": SEED,
    }]).to_csv(
        NATIONWIDE_OUTPUT / "training_metadata.csv",
        index=False,
    )


def main():
    """Run original or nationwide modeling workflow.
    
    Returns
    -------
    None
        Renders output, validates data, or writes files as a side effect.
    
    Examples
    --------
    From the repository root::
    
            uv run python examples/predict_delays.py --nationwide"""
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--nationwide",
        action="store_true",
        help="Train and evaluate the nationwide model.",
    )

    parser.add_argument(
        "--train-fraction",
        type=float,
        default=DEFAULT_TRAIN_FRACTION,
        help=(
            "Fraction of eligible 2025 flights used for "
            "nationwide training (default: 0.15)."
        ),
    )

    args = parser.parse_args()

    if args.nationwide:
        run_nationwide(args.train_fraction)
    else:
        run_original()


if __name__ == "__main__":
    main()
