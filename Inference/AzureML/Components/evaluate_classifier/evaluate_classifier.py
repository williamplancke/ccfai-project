import argparse
import csv
import json
from pathlib import Path

import joblib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix,
    ConfusionMatrixDisplay
)


def main(embeddings, model, output):
    with (embeddings / "metadata.json").open() as f:
        test_metadata = json.load(f)
    with (model / "metadata.json").open() as f:
        model_metadata = json.load(f)
    if test_metadata != model_metadata:
        raise ValueError("Training and test embedding configurations differ")

    with np.load(embeddings / "embeddings.npz") as data:
        X_test = data["embeddings"]
        y_test = data["labels"]
        filenames = data["filenames"]

    classifier = joblib.load(model / "classifier.joblib")
    if not set(y_test).issubset(set(classifier.classes_)):
        raise ValueError("Test dataset contains unknown training labels")

    predictions = classifier.predict(X_test)
    labels = classifier.classes_
    accuracy = accuracy_score(y_test, predictions)
    report = classification_report(
        y_test, predictions, labels=labels, output_dict=True,
        zero_division=0
    )
    matrix = confusion_matrix(y_test, predictions, labels=labels)

    print(f"Accuracy: {accuracy:.2%}")
    print(classification_report(y_test, predictions, labels=labels,
                                zero_division=0))

    output.mkdir(parents=True, exist_ok=True)
    with (output / "metrics.json").open("w") as f:
        json.dump({
            "accuracy": accuracy,
            "macro_f1": report["macro avg"]["f1-score"],
            "test_count": len(y_test),
            "correct_count": int(np.sum(y_test == predictions)),
            "classification_report": report,
            "labels": labels.tolist(),
            "confusion_matrix": matrix.tolist()
        }, f, indent=4)

    with (output / "predictions.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["image", "actual", "predicted", "correct"])
        for filename, actual, predicted in zip(filenames, y_test, predictions):
            writer.writerow([filename, actual, predicted, actual == predicted])

    fig, ax = plt.subplots(figsize=(7, 6))
    display = ConfusionMatrixDisplay(matrix, display_labels=labels)
    display.plot(ax=ax, xticks_rotation=45, colorbar=False)
    ax.set_title("Cat identification - test set")
    fig.tight_layout()
    fig.savefig(output / "confusion_matrix.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.embeddings, args.model, args.output)
