"""Measure the bundled model on synthetic tickets excluded from fitting."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

from backend.semantic import INTENTS, classify

DATA_DIR = Path(__file__).resolve().parent


def load_cases(path):
    with path.open(encoding="utf-8") as file:
        return [tuple(line.rstrip("\n").split("\t")) for line in file if line.strip()]


def evaluate(cases):
    outcomes = []
    times = []
    classify("Warm-up", "Please review this message.")
    for expected, title, message in cases:
        start = perf_counter()
        result = classify(title, message)
        times.append((perf_counter() - start) * 1000)
        outcomes.append((expected, title, result))
    return outcomes, times


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("heldout", "development"), default="heldout")
    args = parser.parse_args()
    outcomes, times = evaluate(load_cases(DATA_DIR / f"{args.split}.tsv"))
    matrix = Counter((expected, result["intent"]) for expected, _, result in outcomes)
    correct = sum(matrix[label, label] for label in INTENTS)
    accepted = sum(count for (_, label), count in matrix.items() if label != "other")
    correct_accepted = correct - matrix["other", "other"]
    print(f"{args.split}: {correct}/{len(outcomes)} exact labels")
    print(f"Accepted {accepted}/{len(outcomes)} cases, {correct_accepted}/{accepted} accepted labels correct")
    print("Expected → predicted    " + " ".join(f"{label:>10}" for label in INTENTS))
    for expected in INTENTS:
        row = " ".join(f"{matrix[expected, predicted]:>10}" for predicted in INTENTS)
        print(f"{expected:>21}   {row}")
    for expected, title, result in outcomes:
        if result["intent"] != expected:
            print(f"  {title}: expected {expected}, classified {result['intent']}")
    print(f"Median warm classify time: {median(times):.3f} ms")


if __name__ == "__main__":
    main()
