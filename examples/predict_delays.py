
"""Train and evaluate predeparture airline delay models."""

from pathlib import Path

import pandas as pd
import joblib

from flightdelaytools import (
    load_flight_data,
    clean_flight_data,
)

from flightdelaytools.modeling import (
    prepare_model_data,
    split_model_data,
    train_delay_models,
    evaluate_delay_model,
)


DATA_PATH = "data/airport_data_combined.csv"
OUTPUT_DIR = Path("outputs/modeling")


def main():
    OUTPUT_DIR.mkdir(
        parents=True, exist_ok=True
    )

    print("\nLoading flight records...")

    flights = clean_flight_data(
        load_flight_data(DATA_PATH)
    )

    data = prepare_model_data(flights)

    print(f"Eligible modeling records: {len(data):,}")
    print(f"Overall delay rate: {data['delayed'].mean():.2%}")

    train, validation, test = split_model_data(data)

    print("\nCHRONOLOGICAL DATA SPLIT")
    print("-" * 50)

    for name, subset in [
        ("Training", train),
        ("Validation", validation),
        ("Testing", test),
    ]:
        print(
            f"{name}: {len(subset):,} flights "
            f"({subset['delayed'].mean():.2%} delayed)"
        )

    print("\nTraining models...")
    models = train_delay_models(train)

    print("\nVALIDATION RESULTS")
    print("-" * 50)

    results = []

    for name, model in models.items():
        metrics = evaluate_delay_model(
            model, validation
        )

        metrics["model"] = name
        results.append(metrics)

    validation_results = pd.DataFrame(results)

    columns = [
        "model",
        "accuracy",
        "precision",
        "recall",
        "roc_auc",
        "average_precision",
        "brier_score",
    ]

    print(
        validation_results[columns]
        .round(4)
        .to_string(index=False)
    )

    validation_results.to_csv(
        OUTPUT_DIR / "validation_results.csv",
        index=False
    )

    # Choose model based on validation ROC-AUC.
    # The test data is not used for this decision.
    best_row = validation_results.sort_values(
        "roc_auc", ascending=False
    ).iloc[0]

    best_name = best_row["model"]
    best_model = models[best_name]

    print(f"\nSelected model: {best_name}")

    print("\nFINAL TEST RESULTS")
    print("-" * 50)

    test_metrics = evaluate_delay_model(
        best_model, test
    )

    for metric, value in test_metrics.items():
        if isinstance(value, (float, int)):
            print(f"{metric}: {value:.4f}")
        else:
            print(f"{metric}: {value}")

    pd.DataFrame([test_metrics]).to_csv(
        OUTPUT_DIR / "test_results.csv",
        index=False
    )

    joblib.dump(
        best_model,
        OUTPUT_DIR / "best_delay_model.joblib"
    )

    print("\nSaved modeling results and model.")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
