import json
import unittest

from backend.model_assets.evaluate import DATA_DIR, load_cases
from backend.model_assets.train import train
from backend.semantic import ENGINE, INTENTS, MODEL_PATH, classify


class SemanticClassificationTests(unittest.TestCase):
    def test_rebuild_matches_the_bundled_model(self):
        rebuilt = json.dumps(train(DATA_DIR / "train.tsv"), sort_keys=True, separators=(",", ":")) + "\n"
        self.assertEqual(MODEL_PATH.read_text(encoding="utf-8"), rebuilt)

    def test_heldout_suggestions_and_abstentions(self):
        cases = load_cases(DATA_DIR / "heldout.tsv")
        correct = {label: 0 for label in INTENTS}
        for expected, title, message in cases:
            with self.subTest(title=title):
                result = classify(title, message)
                self.assertEqual(ENGINE, result["engine"])
                self.assertIn(result["intent"], INTENTS)
                if result["intent"] == "other":
                    self.assertEqual(0.0, result["confidence"])
                    self.assertEqual([], result["signals"])
                else:
                    self.assertGreater(result["confidence"], 0.0)
                    self.assertLessEqual(result["confidence"], 1.0)
                    self.assertGreater(len(result["signals"]), 0)
                    self.assertLessEqual(len(result["signals"]), 3)
                    self.assertTrue(all(signal in f"{title} {message}".casefold() for signal in result["signals"]))
                    self.assertEqual(expected, result["intent"])
                correct[expected] += result["intent"] == expected

        for label in INTENTS:
            cases_for_label = sum(expected == label for expected, _, _ in cases)
            minimum_correct = cases_for_label if label == "other" else cases_for_label - 1
            self.assertGreaterEqual(correct[label], minimum_correct, label)

    def test_conflicting_actionable_intents_abstain(self):
        result = classify(
            "Reset link and repeat payment",
            "My account password recovery link expired. The duplicate payment on our invoice also needs a refund.",
        )
        self.assertEqual("other", result["intent"])
        self.assertEqual([], result["signals"])

    def test_missing_and_vague_text_abstain(self):
        for title, message in (("", ""), ("…", "(???)"), ("Please help", "I don't know what changed.")):
            with self.subTest(title=title):
                result = classify(title, message)
                self.assertEqual({"intent": "other", "confidence": 0.0, "engine": ENGINE, "signals": []}, result)

    def test_typography_and_case_do_not_affect_routing(self):
        standard = classify("Payment method", "Please replace the card used to pay our invoice.")
        equivalent = classify("ＰＡＹＭＥＮＴ ＭＥＴＨＯＤ", "PLEASE REPLACE THE CARD USED TO PAY OUR INVOICE.")
        self.assertEqual("billing", standard["intent"])
        self.assertEqual(standard, equivalent)


if __name__ == "__main__":
    unittest.main()
