
import argparse
import random
import shutil
from pathlib import Path


TRAIN_RATIO = 0.75
RANDOM_SEED = 42

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def split_dataset(dataset, train_output, test_output):

    random.seed(RANDOM_SEED)

    train_output.mkdir(parents=True, exist_ok=True)
    test_output.mkdir(parents=True, exist_ok=True)

    for cat_folder in sorted(dataset.iterdir()):

        if not cat_folder.is_dir():
            continue

        cat_name = cat_folder.name
        pictures = []

        for picture in sorted(cat_folder.iterdir()):
            if picture.is_file():
                if picture.suffix.lower() in IMAGE_EXTENSIONS:
                    pictures.append(picture)

        if len(pictures) < 2:
            raise ValueError(f"Not enough pictures for {cat_name}")

        # Randomize the order of the pictures
        random.shuffle(pictures)

        # Split the pictures into training and testing sets
        split_index = int(len(pictures) * TRAIN_RATIO)

        train_pictures = pictures[:split_index]
        test_pictures = pictures[split_index:]

        # Create a folder for this cat in both output datasets
        train_cat_folder = train_output / cat_name
        test_cat_folder = test_output / cat_name

        train_cat_folder.mkdir(parents=True, exist_ok=True)
        test_cat_folder.mkdir(parents=True, exist_ok=True)

        # Copy training pictures
        for picture in train_pictures:
            shutil.copyfile(
                picture,
                train_cat_folder / picture.name
            )

        # Copy testing pictures
        for picture in test_pictures:
            shutil.copyfile(
                picture,
                test_cat_folder / picture.name
            )

        print(f"Cat: {cat_name}")
        print(f"Training pictures: {len(train_pictures)}")
        print(f"Testing pictures: {len(test_pictures)}")


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--train-output", type=Path, required=True)
    parser.add_argument("--test-output", type=Path, required=True)

    args = parser.parse_args()

    split_dataset(
        args.dataset,
        args.train_output,
        args.test_output
    )
