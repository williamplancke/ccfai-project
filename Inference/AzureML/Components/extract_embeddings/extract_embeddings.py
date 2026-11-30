import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageOps
from transformers import AutoImageProcessor, AutoModel

MODEL_NAME = "AvitoTech/DINO-v2-small-for-animal-identification"
MODEL_REVISION = "a3ea88f20537d9c605da65894243ab68469db1bd" # Commit of the HF repository
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def extract_embedding(image_path, processor, model):
    with Image.open(image_path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        inputs = processor(images=image, return_tensors="pt")

    with torch.inference_mode():
        output = model(**inputs)
        embedding = output.last_hidden_state[:, 0, :]
        embedding = F.normalize(embedding, dim=1)

    return embedding.squeeze(0).numpy()


def main(dataset, output):
    processor = AutoImageProcessor.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    )
    model = AutoModel.from_pretrained(
        MODEL_NAME, revision=MODEL_REVISION
    )
    model.eval()

    embeddings = []
    labels = []
    filenames = []

    for cat_folder in sorted(dataset.iterdir()):
        if not cat_folder.is_dir():
            continue

        for picture in sorted(cat_folder.iterdir()):
            if not picture.is_file():
                continue
            if picture.suffix.lower() not in IMAGE_EXTENSIONS:
                continue

            print(f"Processing {cat_folder.name}/{picture.name}")
            embedding = extract_embedding(picture, processor, model)
            embeddings.append(embedding)
            labels.append(cat_folder.name)
            filenames.append(picture.relative_to(dataset).as_posix())

    if not embeddings:
        raise ValueError(f"No images found in {dataset}")

    output.mkdir(parents=True, exist_ok=True)
    np.savez(
        output / "embeddings.npz",
        embeddings=np.stack(embeddings),
        labels=np.array(labels),
        filenames=np.array(filenames)
    )
    metadata = {
        "model_name": MODEL_NAME,
        "model_revision": MODEL_REVISION,
        "pooling": "cls_token",
        "normalization": "l2",
        "embedding_dimension": int(len(embeddings[0]))
    }
    with (output / "metadata.json").open("w") as f:
        json.dump(metadata, f, indent=4)
    print(f"Extracted {len(labels)} embeddings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.dataset, args.output)
