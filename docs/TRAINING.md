# Training {spot}

The owner, 2026-12-10: "this system should log everything we do with it. when we train, how we train" and "we have
one system, the live that we train. we use our method as that is the approach we asked for".

## One system

There is one {spot}: the live one. Training happens in it, not in copies. Test runs are rounds in the live database,
so they show in the app like any other job. Everything is written to the training log (`journal` table in the live
database). The log is append-only: entries are never changed or deleted.

## The method

1. **Judge.** Someone judges posts themselves, blind to {spot}'s answers: a reference set. It has two parts:
   *practice* (used to find what to teach) and *held_out* (never looked at while writing the notes; used only to
   check). Store it with `reference NAME FILE --language hu`. A reference set is never changed; a new judgement is
   a new set. A held-out part is used for one decision only: once its errors have been looked at, it becomes
   practice, and the next candidate is checked on newly judged posts (for example `claude-hu-20261210b`: the 250
   posts of the first round as practice, 100 new posts as held out).
   **Expert answers** (since 2026-12-11): `feedback import FILE --job JOB` takes the experts' returned sheet as it
   is (check first with `--check`, or in the app: Training, Import expert answers). It splits the set itself: 20% of
   each category held out, chosen by a fixed rule, and posts an earlier set already used as practice stay practice.
   **The held-out rule is kept by code:** `errors ... --part held_out` (or opening the held-out part in the app)
   logs `looked_at`, and `score` then reports that part as `held_out_seen`, never as `held_out`. A held-out part
   that a later set mostly uses as practice counts as looked at too. `references` shows which parts are still unseen.
2. **Train back.** Compare {spot}'s answers with the practice part (`errors --reference NAME`, or the app's
   Training → Answers & Errors: the post, {spot}'s answer and theirs side by side). From its errors only, branch
   a new version of the language notes with `candidate new hu` (or Training → Candidate & Loop → **New Candidate**)
   and edit its versioned note files (`candidate edit` or the in-app editor with live diff): meaning and context,
   never word lists. Live notes are never modified directly, and the live version keeps working meanwhile.
3. **Pass marks first & test in live.** Record repeat-run noise per language with `noise LANG CHANGED TOTAL`
   (Hungarian: 6 of 250, 2.4%). Either run one-click `test hu --reference NAME` (or Training → **Test Candidate**),
   which builds a test sheet from stored reference rows, logs structured noise-aware `pass_marks` first, queues
   the candidate + fresh live held-out baseline rounds ahead of normal work, and runs `score` + `decide`
   automatically when finished — or log structured rules manually with `marks` and compute pass/fail with `decide`.
   Test rounds are never delivered: their files go to `held/`, with the check `not_a_training_test`.
4. **Promote or roll back (owner only).** `promote hu --reason "..."` requires a passing structured `decide` for
   the candidate's exact version (unless `--override` is passed with a reason). The candidate becomes live; the
   pack keeps the old one under append-only `history`; unfinished normal rounds of the old version are retired
   (results kept) and planned again with the new version in the same order. With `--rejudge-done`, finished split-job
   groups are judged again in file order. `rollback hu --reason "..." [--to VERSION] [--rejudge-done]` restores any
   previous version from `history` the same way. Both are also buttons with confirmation dialogs on Training →
   Candidate & Loop.

Everyone acting says who they are with `--by` (`owner`, `claude`, ...). The system adds its own entries: each
version the first time it is used (with a fingerprint of every layer), each test round when done, each pause and
resume, each safeguard pause.

## Reading the log

- `journal` — newest first; `--kind score`, `--language hu`, `--json` for everything with details.
- The app's snapshot carries the latest 30 entries (`journal`).

## History

- Before 2026-12-10 15:51 the log did not exist. The day's training (p8 release, Hungarian hu1, hu2, the reference
  set of 250 posts, the hu2 baseline, hu3) was written into it afterwards at the times it happened, marked
  `backfilled`. The hu2 baseline and the first hu3 test ran in copies (`runs/dev/hu-train-20261210/`), before the
  one-system rule; both are run again in live.
