"""Local support-ticket routing with a supervised n-gram centroid model."""

import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ENGINE = "local-ngram-v1"
INTENTS = ("billing", "technical", "account", "other")
MODEL_PATH = Path(__file__).resolve().parent / "model_assets" / "model.json"
TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)
FIELD_BREAK = re.compile(r"[.!?;\n]+")
STOP_WORDS = frozenset(
    "a about after all am an and any are aren as at be because been before but by can could couldn "
    "did didn do does doesn don every for from get had has have here how i if in into is it its may "
    "me my need needs no not of on one "
    "only or our out please so some than that the their them then there these they this those through to "
    "too up us use want was we were what when where which who why will with won would you your".split()
)
FEATURE_SCALE = {"w": 1.0, "p": 0.9, "c": 0.22}
MIN_AFFINITY = 0.085
MIN_MARGIN = 0.030
MIN_RELATIVE_MARGIN = 0.27
MIN_SIGNAL_MARGIN = 0.029
CONFLICT_AFFINITY_RATIO = 0.60


def _features(title, message):
    features = set()
    for field in (title[:200], message[:10_000]):
        normalized = unicodedata.normalize("NFKC", field).casefold()
        for sentence in FIELD_BREAK.split(normalized):
            tokens = TOKEN.findall(sentence)
            content_words = {word for word in tokens if len(word) > 1 and word not in STOP_WORDS}
            features.update("w:" + word for word in content_words)
            features.update(
                "p:" + left + " " + right
                for left, right in zip(tokens, tokens[1:])
                if left in content_words and right in content_words
            )
            for word in content_words:
                if len(word) < 4:
                    continue
                bounded = "^" + word + "$"
                features.update(
                    "c:" + bounded[start:start + size]
                    for size in (3, 4, 5)
                    for start in range(len(bounded) - size + 1)
                )
    return features


def _vector(features, idf, unknown_idf):
    weights = {
        feature: FEATURE_SCALE[feature[0]] * idf.get(feature, unknown_idf)
        for feature in sorted(features)
    }
    norm = math.sqrt(sum(weight * weight for weight in weights.values()))
    if not norm:
        return weights
    return {feature: weight / norm for feature, weight in weights.items()}


@lru_cache(maxsize=1)
def _load_model():
    with MODEL_PATH.open(encoding="utf-8") as file:
        model = json.load(file)
    if model["engine"] != ENGINE or tuple(model["labels"]) != INTENTS:
        raise ValueError("Incompatible triage model")
    return model


def _support(weights, label, runner_up, profiles):
    profile = profiles[label]
    comparison = profiles[runner_up]
    candidates = []
    for feature, weight in weights.items():
        if feature.startswith("c:"):
            continue
        advantage = profile.get(feature, 0.0) - comparison.get(feature, 0.0)
        if advantage >= MIN_SIGNAL_MARGIN:
            candidates.append((advantage * weight, feature[2:]))
    candidates.sort(key=lambda item: (-item[0], item[1]))
    signals = []
    covered_stems = set()
    for _, phrase in candidates:
        # Closely related forms such as bill and billed count as one cue.
        phrase_stems = {word[:4] for word in phrase.split()}
        if phrase_stems <= covered_stems:
            continue
        signals.append(phrase)
        covered_stems.update(phrase_stems)
        if len(signals) == 3:
            break
    return signals, len(covered_stems)


def classify(title, message):
    """Return a routing suggestion and an uncalibrated evidence score.

    Other represents manual review, including weak or conflicting evidence.
    Signals are short phrases shared by the input and training vocabulary.
    """
    result = {"intent": "other", "confidence": 0.0, "engine": ENGINE, "signals": []}
    features = _features(title, message)
    if not features:
        return result

    model = _load_model()
    profiles = model["profiles"]
    weights = _vector(features, model["idf"], model["unknown_idf"])
    affinities = {
        label: sum(weight * profiles[label].get(feature, 0.0) for feature, weight in weights.items())
        for label in INTENTS
    }
    label, runner_up, *_ = sorted(INTENTS, key=affinities.get, reverse=True)
    affinity = affinities[label]
    margin = affinity - affinities[runner_up]
    if label == "other" or affinity < MIN_AFFINITY:
        return result
    if margin < MIN_MARGIN or margin / affinity < MIN_RELATIVE_MARGIN:
        return result

    signals, support_count = _support(weights, label, runner_up, profiles)
    if support_count < 2:
        return result
    rival_cutoff = max(MIN_AFFINITY, CONFLICT_AFFINITY_RATIO * affinity)
    if runner_up != "other" and affinities[runner_up] >= rival_cutoff:
        _, competing_count = _support(weights, runner_up, label, profiles)
        if competing_count >= 3:
            return result

    # Both absolute separation and separation relative to the top match contribute.
    strength = math.sqrt(min(1.0, margin / 0.18) * (margin / affinity))
    return {"intent": label, "confidence": round(strength, 3), "engine": ENGINE, "signals": signals}
