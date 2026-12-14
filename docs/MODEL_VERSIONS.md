# Model versions

{spot} refers to its AI work by four fixed role names. Reports and letters show the role name and a version
number only, for example `The Judge v1`. **The model behind a role may change over time. Every change gets the
next version number and is recorded here, and every delivery's evidence record states which model was behind
each role and version.** The machine-readable copy is [`model_versions.json`](model_versions.json); the scripts
that build delivery files read it and refuse to write a report for a model that is not in it.

| Role | Task | How it is asked |
|---|---|---|
| **The Judge** | Reads one post and returns a category, a quotation from the post, a short reason and whether it is unsure. It never sees the sender's category. | One request per post |
| **The Cleaner** | Receives only the fixed instructions, so the previous post cannot influence the next one. | One short request before each post |
| **The Shortener** | Rewrites a reason that is over 600 characters in at most two short sentences. It cannot change the category. | Only when the Judge's reason is too long |
| **The Healer** | Judges a harmless made-up post to find out whether the model still works, when five rows in a row failed. It never touches client data. | Only after five failures in a row |

Software, not an AI role, compares the Judge's category with the sender's, checks the quotation and runs the
checks on each group.

## Current

| Role | Version | Model | Digest | Judging instructions | In use since |
|---|---|---|---|---|---|
| The Judge | v1 | qwen3.8:27b | 47951e4a6661 | p4-788a9ce0de66 (`checker/prompts/base.txt`, `tail.txt`) | 2026-12-01 |
| The Cleaner | v1 | qwen3.8:27b | 47951e4a6661 | the fixed part of the same instructions | 2026-12-01 |
| The Shortener | v1 | qwen3.8:27b | 47951e4a6661 | `checker/prompts/condense.txt` | 2026-12-01 |
| The Healer | v1 | qwen3.8:27b | 47951e4a6661 | a fixed harmless post (`CANARY_POST` in `checker/engine.py`) | 2026-12-01 |

Settings for all four: temperature 0, top_k 1, context 12288 (8192 until 2026-12-13), thinking off, seed 20261130.

## History

| Date | Change |
|---|---|
| 2026-12-01 | One model for all four roles, released with judging instructions p4-788a9ce0de66. The earlier several-model setup (voters, main answerer, second checker, judge lane with JEV) was switched off. |
| 2026-12-13 | Context 8192 → 12288 (owner; training log 146, 150): with the Hungarian notes, posts over about 8,500 characters no longer fit. Same model and roles; normal posts gave the same answers in the test, memory did not grow. |

## When a model changes

1. Change the model in `checker/config.py` and, if the instructions change, the language pack's tested version.
2. The worker holds open rounds when the model or instructions change (see the runbook); plan new rounds.
3. Add the next version number for each changed role to `model_versions.json`, add a row to History and update Current.
4. Agree with the owner how the new model is validated before it is used for deliveries (see the production plan).
