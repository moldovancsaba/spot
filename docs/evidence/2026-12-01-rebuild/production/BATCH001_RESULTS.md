# Batch 001: flagged positions 1-500, German, 2026-12-01

Version p4-788a9ce0de66, `qwen3.8:27b`. Batch `de-20261201-340bce9900`. Delivered:
`spot_box/check/out/de/de_flagged_batch001_pos0001-0500__spot_de-20261201-340bce9900_r2.xlsx`.

## Round 1: stopped early after 30 rows (nothing delivered)
Quotes not found 3 of 30 (limit 8%). Cause: text copied from LinkedIn has a `hashtag` line before each
hashtag, and the model leaves it out when quoting. 27 of 62,024 posts have it; 6 were in the first 30.
Fix in `checker/verdict.py` (`ground_in_post`), marked `QUOTE_IGNORES_COPIED_HASHTAG_LABEL`. Model, prompt,
model input and limits unchanged, so the version number is unchanged although this check is newer than the
release. 57 tests pass; two looser versions of the rule each fail a test. Of the 30 saved answers the three
changed from unsure to 1 dispute and 2 confirm; 27 identical.

## Round 2: complete, all checks that could run passed
- 499 rows have an outcome, 1 failed. Of the 499, 1 is an empty post (not assessed). The failed one is batch
  row 253 (2,188 characters): the short explanation came out too long or cut off in all 3 tries. In the
  file both show `not_assessed`. 2 other rows needed one retry.
- Verdicts: confirm 238, dispute 223, unsure 37, not assessed 2.
- Disputes: 164 their antisemitic / ours clean (145 of them their Anti-Israel, 10 their Holocaust Denial),
  35 different antisemitic category, 24 their clean / ours antisemitic. Who is right is not known.
- Their Holocaust Denial flags (21): 3 confirm, 18 dispute.
- Their file's 3 columns identical on 500 rows; no formula cells.
- Category mix against the 100-row pilot: largest change 6 points.
- Quotes not backed 12 of 498 (2.4%), all marked unsure: 3 order swapped, 7 words skipped or single words
  joined, 2 with words not in the post. Row 115 (7,854 characters) put the model's own rule text in the
  quote field; row 166 garbled one word.
- 464 new model answers (34 reused: 30 from round 1, 4 repeated posts). Seconds per row: mean 7.7, median
  6.8, p90 11.4, max 33.3; 61 over 10 s. Clock time per new row, including retries: 8.0 s.
- At 8.0 s, the 32,081 flagged rows left would take about 3.0 days.

## How far to trust the judgments (added 2026-12-01)
From the released version's run on 197 held-out test posts (`../checker-validation/e2e-final`), against an
**AI-labelled** reference. These are not the accuracy of this batch: the test set leans to hard cases (the
reference disagrees with the incoming flag on 123 of 197) and was used to compare several versions.

| SPOT's decision | Reference agrees with SPOT |
|---|---|
| confirm | 50 of 62 |
| dispute: they say antisemitic, SPOT says clean | 46 of 53 (of their Anti-Israel: 19 of 21) |
| dispute: different antisemitic category | 41 of 73 (with their flag 13, with neither 19) |
| dispute: they say clean, SPOT says antisemitic | 0 of 4 (with their flag all 4; very small sample) |

- Base rate for the second line: the reference calls 62 of the 164 posts they flagged clean (38%).
- By the label SPOT gave, all verdicts: Not Antisemitic 75/84, Anti-Israel 28/41, Conspiracy 28/39,
  Classical 4/18, Holocaust Denial 1/9, Latent 0/3, Anti-Judaism 3/3. In this batch: Classical 15,
  Holocaust Denial 9, Latent 6.
- Their Holocaust Denial flags in the test (14): the reference keeps that category on 1. So a low
  agreement with this flag is not by itself surprising; SPOT's own Holocaust Denial label is weak.

## Swap: requirement not met
- Round 2, 62 minutes: **1,745 MB written**, 1,136 MB read back; swap in use 0.86 -> 1.42 GB.
  Round 1, 4 minutes: 147 MB written, in the first minute while the model loaded.
- About 1.3 GB came between 09:48 and 09:53 (free memory 19-24%); 368 MB at 10:10, a minute spent
  retrying row 253.
- Not explained by long posts: 17 minutes had a post over 4,000 characters; 3 of them had a write of
  10 MB or more.
- Cause not established: the logger records the model's memory only, not other apps. The Claude app and
  some analysis commands were running on the Mac during the run.
- Model 21-24 GB throughout. Unloaded after the run (free memory 89%).
- The 22-minute final check wrote 0 MB, so short clean runs do not prove it.
