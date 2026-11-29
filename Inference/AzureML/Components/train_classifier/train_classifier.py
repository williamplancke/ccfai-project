import argparse
import shutil
from pathlib import Path

import joblib
import numpy as np
from sklearn.svm import SVC


def main(embeddings, output):
    with np.load(embeddings / "embeddings.npz") as data:
        X_train = data["embeddings"]
        y_train = data["labels"]

    if len(np.unique(y_train)) < 2:
        raise ValueError("Training requires at least two cat identities")

    classifier = SVC(kernel="rbf", C=1.0, gamma="scale")
    classifier.fit(X_train, y_train)

    output.mkdir(parents=True, exist_ok=True)
    joblib.dump(classifier, output / "classifier.joblib")
    shutil.copyfile(embeddings / "metadata.json", output / "metadata.json")

    print(f"Trained on {len(y_train)} images")
    print(f"Classes: {classifier.classes_}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.embeddings, args.output)
