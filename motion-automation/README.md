# Relay Desk · Decisions in motion

This 44-second mobile-first product film follows a fictional billing case from intake to an internal handoff, a shadow policy comparison and a closure audit. Interface elements and transitions are animated in code. On-screen evidence comes from a temporary instance of the real ticket API.

## Source of truth

Run `python3 motion-automation/capture_story.py` from the app root to exercise the service and capture fresh synthetic decisions in `story-data.js`. The snapshot contains the classification, versioned policy and ledger excerpts, review, task and comparison actually returned. Re-capturing creates new event timestamps. The snapshot used for the release lives alongside the scene.

The model classifies text locally. Policy evaluation and reply drafts use explicit rules and templates. Operator approval creates an internal task. Customer messages and payment operations are not sent. The model's synthetic holdout score has a narrower scope than performance on real customers.

## Render

Install the project's verification npm dependencies and Google Chrome, or set `CHROME_BIN`. Install FFmpeg and NumPy in your Python environment. Render from this directory.

```sh
(cd audio/edition-03 && sh fetch_samples.sh && python3 score.py)
node render.mjs
sh assemble.sh
```

`RELAY_FRAMES` can point to a temporary output directory. The renderer exports 1,320 PNG frames. FFmpeg combines those frames with the original 44-second score at 00:00. The [score source](audio/edition-03/score.py) combines sampled electric piano and percussion with synthesized bass and organ.

The current review edit holds the camera still while a reviewer types and approves. The full draft and review card are inside the portrait safe area. The audio for this cut was composed by Claude Opus 5.5.
