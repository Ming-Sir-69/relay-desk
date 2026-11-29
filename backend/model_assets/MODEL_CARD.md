# Relay Desk local routing model

`local-ngram-v1` suggests a specialty for English support tickets. The input is the ticket title and message. Relay Desk loads the bundled 149 KB model on first use and runs inference in its Python process. It requires Python's standard library. The model makes no network calls and does not use customer names, API keys, or external services.

| Output | Meaning |
| --- | --- |
| `billing` | Billing records, payments, refunds, pricing, or subscription charges |
| `technical` | Software errors, broken integrations, and import or export failures |
| `account` | Access, credentials, invitations, membership, and permissions |
| `other` | Manual review for off-topic, weak, or competing evidence |

## Training and inference

The training file contains 125 original synthetic English tickets, with 35 billing and 30 examples in each of the other three categories. The trainer learns term weights and a normalized profile for each class. It uses TF-IDF features for whole words, adjacent words, and character sequences within words. Inference compares the ticket vector with the learned profiles. The runner-up margin and overlapping learned terms determine whether the model has enough evidence to make a suggestion. When two specialties have strong competing evidence, the model sends the ticket to manual review.

For a suggested specialty, `signals` contains up to three normalized words or phrases that occurred in the input and contributed to the selection. `confidence` ranges from 0 to 1 and expresses the strength of the separation between the two top matches. It has no probabilistic calibration. Manual review returns zero and an empty signal list.

## Evaluation

The separate 29-ticket development file informed the routing thresholds. It scored 28/29, with one software issue left for manual review. The thresholds and profiles were then held fixed for a fresh, separately worded 36-ticket synthetic set.

| Expected outcome | Correct | Total |
| --- | ---: | ---: |
| Billing | 8 | 8 |
| Technical | 8 | 8 |
| Account | 8 | 8 |
| Manual review | 12 | 12 |
| Overall | 36 | 36 |

The held-out review cases included unrelated text, a non-English request, vague requests and two tickets with competing specialty issues. Warm inference on this 36-ticket sample had a median of 0.114 ms on an Apple M4 with Python 3.14.7. The evaluation covers the model call on short samples. It excludes initialization, HTTP, database and browser time.

The small, hand-authored evaluation measures only these synthetic cases. Unfamiliar wording, mixed languages, negation, quoted text, or several requests in one ticket can reduce accuracy. The resulting suggestions are for operator review. Changes to training data or thresholds require a new independent evaluation to measure behavior on unseen cases.

## Reproduce locally

Run from the Relay Desk project directory.

```sh
python3 -m backend.model_assets.train
python3 -m backend.model_assets.evaluate --split development
python3 -m backend.model_assets.evaluate
python3 -m unittest discover -s tests -p 'test_semantic.py' -v
```
