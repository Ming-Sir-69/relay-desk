# Relay Desk · Decisions in motion

This 46-second mobile-first product film follows a fictional billing case from intake to an internal handoff, a shadow policy comparison and a closure audit. Interface elements and transitions are animated in code. On-screen evidence comes from a temporary instance of the real ticket API.

## Source of truth

Run `python3 motion-automation/capture_story.py` from the app root to exercise the service and capture fresh synthetic decisions in `story-data.js`. The snapshot contains the classification, versioned policy and ledger excerpts, review, task and comparison actually returned. Re-capturing creates new event timestamps. The film uses shortened display IDs for its synthetic records. The release snapshot lives alongside the scene.

The model classifies text locally. Policy evaluation and reply drafts use explicit rules and templates. Operator approval creates an internal task. Customer messages and payment operations are not sent. The model's synthetic holdout score has a narrower scope than performance on real customers.

## Render

Install the project's verification npm dependencies and Google Chrome, or set `CHROME_BIN`. Install FFmpeg and NumPy in your Python environment. Render from this directory.

```sh
(cd audio/edition-08 && python3 mix.py)
node render.mjs
sh assemble.sh
```

`RELAY_FRAMES` can point to a temporary output directory. The renderer exports 1,380 PNG frames. FFmpeg combines them with the final mix at 48 kHz. The [mixing script](audio/edition-08/mix.py) edits the original guitar performance at its recorded tempo. The release includes the complete mix and a music-only version.

## Music credits

The acoustic guitar was performed and recorded by Kevin Boucher (kvgarlic). The paper sound was recorded by BenjaminNelan. Their recordings are available under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Source pages: [fingerpicked guitar](https://freesound.org/people/kvgarlic/sounds/209334/) and [Paper Rustle](https://freesound.org/people/BenjaminNelan/sounds/353125/). The two bundled MP3 files are the inputs used for this edition.
