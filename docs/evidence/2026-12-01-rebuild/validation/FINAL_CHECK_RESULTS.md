# Final version p4-788a9ce0de66 on the 197 held-out posts, 2026-11-30, 23:27 to 23:49

Verdict against `PASS_MARK_final.md`: **missed one mark** (exact category 70.6%, needed 71.0%: one post
short). Seven marks passed. By the rule written before the run it stays held until the owner decides.

| | Final | Original prompt, first run (195 posts) | Original prompt, second run (197) |
|---|---:|---:|---:|
| Antisemitic yes/no right | 85.3 | 83.6 | 85.3 |
| Antisemitic caught | 91.2 | 91.1 | 90.2 |
| False alarm on clean | 21.1 | 24.5 | 20.0 |
| Exact category | 70.6 | 70.3 | 73.1 |

The same original prompt scored 70.3% and 73.1% exact in two runs, so the 71.0 mark sits inside normal
run-to-run variation. The reference is AI-labelled, and these posts have been used to compare several
versions.

- Seconds per row: mean 6.8, median 5.9, p90 8.8, max 27.8; 15 of 197 over 10 s. Second call on 9 rows
  (median 22.3 s).
- Quotes not backed 0.5%; longest delivered reason 599 characters; no failed rows, retries or early stop.
- Memory over 22 minutes: **nothing written to swap**; 109 MB read back; swap in use fell 1.28 -> 1.17 GB;
  model 23-24 GB throughout; free 30-35%. (The 100-row pilot had one 168 MB write burst.)

## Release, 2026-12-01

The owner answered "Release it", accepting the one-post miss.

- `checker/languages/de.json` now records p4-788a9ce0de66 as the tested version; 54 of 54 tests pass.
- Pilot batch `de-20261130-9a8b8d3033` round 3 reused all 100 saved answers. All automatic checks passed
  except the comparison with an earlier batch, skipped because there is none. Delivered to
  `spot_box/check/out/de/`.
- Against the held round 2 file, only `SPOT Result ID`, `SPOT Round` and `SPOT Checked At` differ.
- Not done: full German run, 24/7 service, git commit.
