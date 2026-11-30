import argparse
import csv
import json
from pathlib import Path

import joblib
import torch
import torch.nn.functional as F
from PIL import Image, ImageOps
from transformers import AutoImageProcessor, AutoModel

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png'}


def extract_embedding(image_path, processor, model):
    with Image.open(image_path) as image:
        image = ImageOps.exif_transpose(image).convert('RGB')
        inputs = processor(images=image, return_tensors='pt')

    with torch.inference_mode():
        output = model(**inputs)
        embedding = output.last_hidden_state[:, 0, :]
        embedding = F.normalize(embedding, dim=1)

    return embedding.squeeze(0).numpy()


def main(dataset, model_path, output):
    with (model_path / 'metadata.json').open() as file:
        metadata = json.load(file)

    if metadata['pooling'] != 'cls_token' or metadata['normalization'] != 'l2':
        raise ValueError('Unsupported embedding configuration')

    classifier = joblib.load(model_path / 'classifier.joblib')
    if classifier.n_features_in_ != metadata['embedding_dimension']:
        raise ValueError('Classifier and embedding dimensions do not match')

    output.mkdir(parents=True, exist_ok=True)
    pictures = []
    for picture in sorted(dataset.rglob('*')):
        if picture.is_file() and picture.suffix.lower() in IMAGE_EXTENSIONS:
            pictures.append(picture)

    if pictures:
        processor = AutoImageProcessor.from_pretrained(
            metadata['model_name'], revision=metadata['model_revision']
        )
        model = AutoModel.from_pretrained(
            metadata['model_name'], revision=metadata['model_revision']
        )
        model.eval()

    results = []
    failed = 0
    for picture in pictures:
        filename = picture.relative_to(dataset).as_posix()
        try:
            embedding = extract_embedding(picture, processor, model)
        except OSError as ex:
            results.append({'image': filename, 'cat_id': None,
                            'status': 'error', 'error': str(ex)})
            failed += 1
            continue

        prediction = classifier.predict(embedding.reshape(1, -1))[0]
        results.append({'image': filename, 'cat_id': str(prediction),
                        'status': 'ok', 'error': None})
        print(f'{filename}: {prediction}')

    with (output / 'predictions.json').open('w') as file:
        json.dump(results, file, indent=4)

    with (output / 'predictions.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=['image', 'cat_id', 'status', 'error'])
        writer.writeheader()
        writer.writerows(results)

    print(f'Classified {len(pictures) - failed}/{len(pictures)} images')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, required=True)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.dataset, args.model, args.output)
