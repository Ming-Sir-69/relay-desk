"""Rebuild the bundled model with python3 -m backend.model_assets.train."""

import json
import math
from collections import Counter
from pathlib import Path

from backend.semantic import ENGINE, INTENTS, MODEL_PATH, _features, _vector

DATA_DIR = Path(__file__).resolve().parent


def train(path):
    documents = []
    with path.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue
            label, message = line.rstrip("\n").split("\t")
            if label not in INTENTS:
                raise ValueError(f"Unknown training class: {label}")
            documents.append((label, _features("", message)))

    counts = Counter(label for label, _ in documents)
    if set(counts) != set(INTENTS):
        raise ValueError("Training corpus must include every class")

    frequencies = Counter(feature for _, features in documents for feature in features)
    total = len(documents)
    idf = {
        feature: round(math.log((1 + total) / (1 + count)) + 1, 6)
        for feature, count in frequencies.items()
        if count >= 2 or feature.startswith("w:")
    }
    unknown_idf = round(math.log((1 + total) / 2) + 1, 6)

    centroids = {label: Counter() for label in INTENTS}
    for label, features in documents:
        vector = _vector(features, idf, unknown_idf)
        centroids[label].update({feature: weight for feature, weight in vector.items() if feature in idf})

    # An L2-normalized class centroid makes dot products cosine similarities.
    profiles = {}
    for label, totals in centroids.items():
        norm = math.sqrt(sum(weight * weight for weight in totals.values()))
        profiles[label] = {feature: round(weight / norm, 6) for feature, weight in totals.items()}

    return {
        "engine": ENGINE,
        "labels": INTENTS,
        "training_examples": dict(counts),
        "unknown_idf": unknown_idf,
        "idf": idf,
        "profiles": profiles,
    }


def main():
    model = train(DATA_DIR / "train.tsv")
    serialized = json.dumps(model, sort_keys=True, separators=(",", ":")) + "\n"
    MODEL_PATH.write_text(serialized, encoding="utf-8")
    print(f"Trained on {sum(model['training_examples'].values())} tickets using {len(model['idf'])} features.")


if __name__ == "__main__":
    main()
