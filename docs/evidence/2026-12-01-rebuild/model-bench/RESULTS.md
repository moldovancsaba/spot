# One-model flag check, 2026-11-30

One blind call per post to a local model (it never sees the incoming flag), prompt `P1` in `bench.py`,
built from the APL guide. German only. Quality is measured against `goldset_2026-11-16.jsonl`, which is
**AI-labelled** (see `docs/GOLD_SET_ACCEPTANCE_2026-11-11.md`), so it is not accuracy against human truth,
and a large model may agree with it more than people would. The set leans toward hard cases.

## Held-out posts, `qwen3.8:27b`, with `top_k=1` (same 146 posts per line)

| | yes/no right | catches antisemitic | false alarm on clean | exact category | macro-F1 |
|---|---:|---:|---:|---:|---:|
| One call, 27B | 84.9% | 91.5% | 23.4% | 69.9% | 0.64 |
| SPOT's saved result | 68.5% | 96.3% | 67.2% | 30.1% | 0.26 |
| SPOT's saved qwen2.5 first vote | 76.0% | 97.6% | 51.6% | 50.7% | 0.43 |

All 195 usable held-out posts, 27B: 83.6% yes/no, 70.3% exact. 2 of 197 answers unusable.
Quote found in the post: 96.9%. Every reason distinct. "unsure" used on only 2.1%.
Seconds per row once loaded: mean 6.6, median 6.4, p90 9.1, max 13.6. Model size per Ollama: 20.7 GB.

## Prompt choice (103 development posts, never reused for the held-out score)

`qwen2.5:7b` P1 and the stricter P2 both scored 69.1% yes/no (P2 traded recall for fewer false alarms).
P1 kept. `qwen3.8:27b` P1 on development: 76.5% yes/no, 70.4% exact (run before the `top_k` fix).

## Repeatability

- Without `top_k=1`, three back-to-back calls on one post gave different categories. Temperature 0 was
  not enough on this model (MLX engine).
- With `top_k=1`, back-to-back calls matched word for word (2 posts x 3).
- Same posts in a different order: 17/20 same category, 10/20 identical text. Cause not confirmed;
  reuse of cached prompt state is a guess.

## Second round with the same model (random 61 of 129 disputed held-out posts)

Round 1 72.1% yes/no and 65.6% exact; round 2 73.8% and 67.2%. No measurable gain at this sample size,
about 6.7 s more per disputed post. A different second model was not tested.

## 100 random rows of the incoming system's flags (run BEFORE the `top_k` fix)

Confirm 51; disputes "their antisemitic, we say clean" 23; "their clean, we say antisemitic" 8;
both antisemitic but other category 10; unsure 6; unusable 2. Agreement is not accuracy.

## Memory

About 700 calls to the 27B over about 80 minutes: swap in use rose from 1.0 GB and then stayed between
2.8 and 3.4 GB; free memory 23-35%. This is not a 24/7 soak test. JEV idle (1.4 GB), Apertus service and
other Ollama models unloaded.

## Not tested

`gemma2:9b` and `llama3.1:8b` with the new prompt; languages other than German; a different second
model; parallel requests; long-run (days) stability.

## Rerun

    python3 -I bench.py --model qwen3.8:27b --prompt P1 --split held
    python3 -I score.py --split held --stored results/qwen3.8-27b__P1.jsonl
    python3 round2.py --split held

Files ending `sampled` are the earlier, partly random 27B runs.
