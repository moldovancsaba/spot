# {spot} production plan: environment and workflow

Written 2026-12-02 on the owner's request. Status: **proposal**. Nothing in it is built unless this document
says "done". Decisions the owner still has to make are listed in section 7.

## 1. What production means for {spot}

{spot} is a sovereign judgement engine. It runs 24/7 without a person in the loop:

- it receives sheets of posts that another system flagged, in any language it knows;
- **The Judge** assesses each post without seeing the other system's category, and software compares the two;
- it delivers the result **as soon as a group is finished**, in the sender's own format, with an evidence file;
- it learns from the analysis that comes back, from time to time, and switches to a better version by itself
  only when an automatic check shows that the new version is better;
- it restarts the Mac every night at 01:00 and comes back by itself;
- it never stops to wait for a person. When something goes wrong it repairs, retries or sets the item aside, and
  says so in its daily status report.

"No more testing" (owner, 2026-12-02) means no test campaigns run by hand. The automatic checks inside the
workflow stay: they are how a humanless system knows that a delivery or a new version is sound.

## 2. Where we are on 2026-12-02

| Requirement | State |
|---|---|
| Runs 24/7 | **done**: `spot-checker` under launchd since 2026-12-01 |
| Nightly restart at 01:00, comes back by itself | **done**: worked on 2026-12-02 01:00, judging again after 57 s |
| Under 10 s per row | mostly: last 24 h mean 7.4 s, median 6.5 s, 8% of rows over 10 s (long posts) |
| No swapping | **not met**: cause found and reduced (guard fix 13:20, about 13 GB per hour written instead of 53); a whole night not yet watched |
| Check another system's flags and explain | **done** for German |
| Report = sender's sheet, strictly extended | done **by hand** for the first 500 rows; the worker still writes the internal 27-column report |
| Role names instead of model names, version numbers | done by hand; register in `docs/MODEL_VERSIONS.md` |
| No empty cells | done by hand; the worker's report still leaves ten columns empty |
| Evidence file with every delivery | done by hand for the first delivery |
| Result written to the output folder automatically | done for the internal report; not for the client format |
| No waiting for a person | **not met**: the worker can still pause itself, stop a round early without resuming, hold a file, or block a round after a model change (it has paused itself 0 times so far) |
| Identify new languages | built in the separate copy `runs/dev/build-20261201/`, **not installed** |
| Rules for a new language, from documents | built in the separate copy, meaning-based (not word lists), **not tested with the real model, not installed** |
| Related documents folder (manual or automatic) | built in the separate copy, **not installed** |
| Reports on the most dangerous rows | built in the separate copy; on 157 antisemitic rows: 7 critical, 18 high, 18 elevated, 114 standard; 47 of 48 quoted signs found in the post; **not reviewed, not installed** |
| Learns from returned analysis | **not built**; the format of returned analysis is not known yet |
| Records and evidence kept with the code | partly; **nothing committed to Git since 2026-11-30** (`VERSION` still 0.5.2) |
| Languages | German only (62,024-row sheet: 12,224 rows done, about 49,800 left, about 4.4 days at the current speed) |

## 3. Production environment

### Machine

| Item | Now | Production |
|---|---|---|
| Computer | Mac mini, Apple M6, 32 GB | **decision 7.1**: keep the 32 GB Mac with the fixes below, or move to a Mac with 64 GB or more |
| Memory use | model 18.2 GB; the model server plans about 24 GiB and its cache surges to 30–31 GB | on 64 GB the surges fit without swapping; on 32 GB they can only be reduced |
| Disk | 283 GB free; {spot}'s data 42 MB | keep 100 GB free; alarm in the daily status report under 50 GB |
| Login | automatic login, FileVault off (needed for unattended start) | the same; physical access to the Mac must be controlled instead |
| Power cut | the Mac does not switch itself on (`autorestart` 0) | switch on after a power cut (`sudo pmset -a autorestart 1`, owner types the password) |

### Software

| Item | Production rule |
|---|---|
| macOS | automatic installation **off** (now on); updates monthly in a planned window, followed by the restart check (`checker/ops/check_after_restart.py`) |
| Model server (Ollama 0.40.19) | no update by itself: how this version of the Ollama app can be kept from updating is still to be found out; a new version only together with a model-version change (section 5.4); a health check comparing the running version with the recorded one is to be built |
| Model server settings | one request slot, kept by `spot-ollama-guard` (done) |
| Models | the register `docs/model_versions.json` is the only place with exact model names; reports show `The Judge v1` and so on |
| Processes | every background item has a readable name (`spot-checker`, `spot-ollama-guard`, `spot-nightly-restart`, ...) |

### Background jobs (target list)

| Job | When | What | State |
|---|---|---|---|
| `com.spot.checker` | always | the worker | done |
| `com.ollama.serve` (`spot-ollama-guard`) | every 30 s | keeps the model server running with its setting | done |
| `com.spot.nightly-restart` | 01:00 | restarts the Mac once a day | done |
| `com.spot.nightly-care` (new) | 00:45 | copy the database to a dated backup (keep 14), shorten logs, write the daily status report | to build |
| `com.spot.app` | at login | the app | done |

### Folders (the "box")

```
spot_box/check/
  in/<language>/        sheets to process; any sheet dropped here is taken first
  backlog/<language>/   large sheets cut into groups of 500
  out/<language>/       what is delivered: client file + evidence file per group, combined file per job
  details/<language>/   internal details and checks
  returns/<language>/   analysis that comes back (new)
  knowledge/<language>/ documents and rules for a language (new, from the separate copy)
  status/               daily status report (new)
  superseded/           earlier versions of delivered files, never deleted
```

## 4. Workflow

```
sheet arrives ──► language identified ──► cut into groups of 500 ──► for each post:
                                                                       The Cleaner  (clean start)
                                                                       The Judge    (category, quote, reason)
                                                                       The Shortener (only long reasons)
                                                                       software compares with their category
group finished ──► 13 automatic checks ──► client file + evidence file ──► out/<language>/
                        │ a check fails                                    (and the dangerous-rows report)
                        └──► repaired or retried automatically; set aside with a written reason if it cannot be
whole job finished ──► one combined client file for the whole sheet + evidence + covering letter draft
analysis comes back ──► returns/ ──► stored as labels ──► learning cycle (section 5.4)
every night ──► 00:45 backup and status report ──► 01:00 restart ──► everything starts again by itself
```

The Healer runs only when five rows in a row fail. If the model still works, those rows are recorded as failed
and the work goes on; if it does not, the rows are put back and the worker retries after 10 minutes (the code
as it is today).

## 5. What has to be built, in order

Each package says when it is done. Packages 1–3 are needed before the system can be called production.

### 5.1 Delivery in the client format, by the worker itself

**Status 2026-12-02: per-group delivery installed at 15:31 and done** (client file, evidence PDF, file check, format
files): the three groups that finished next (16:23, 17:23, 18:32) arrived by themselves with every check passed.
Still to build: the combined file for a whole job and the draft covering letter.

- The worker writes, for every finished group, the client file (sender's sheet strictly extended, role names
  with version numbers, no empty cells) and the evidence PDF, into `out/<language>/`, exactly as the hand-made
  first delivery (`runs/dev/client-first500-20261201/`).
- When the whole job is finished, one combined file for the whole sheet, its evidence file and a draft covering
  letter.
- The separate file check runs on every delivered file; a file that fails is rebuilt, not delivered.
- **Done when:** the next three finished groups appear in `out/` in the client format without anybody doing
  anything, and their checks pass.

### 5.2 No waiting for a person

- Take over from the separate copy: repair and retry instead of stopping a round early; no self-pause after bad
  groups; a model or instruction change starts new rounds by itself; long posts judged in parts.
- The separate copy was built before the report layout, the client format and the guard change; it is merged
  into the live code, not copied over it.
- **Done when:** the worker has no code path that waits for a person, and every set-aside item is listed with
  its reason in the daily status report.

### 5.3 Memory and speed

- Watch the night of 2026-12-02/03 with the 16 GB guard limit (recorder runs until about 01:00).
- If swap writing stays high: reduce the model server's cache (a model-server version with a cache limit, or a
  smaller context), or move to the larger Mac (decision 7.1).
- Speed: long posts are the rows over 10 s; judging long posts in parts (from the separate copy) and the dangerous
  -rows check (about +1.1 s per row on average) are weighed together.
- **Done when:** a whole day's swap writing is under the target in decision 7.2, and the day's mean time per row
  is under 10 s.

### 5.4 Learning from returned analysis (humanless)

1. **Intake:** analysis that comes back is dropped in `returns/<language>/`; rows are matched by `SPOT Result ID`
   (already in every delivered row). The format is decision 7.4.
2. **What learning changes**, from cheapest to most expensive:
   - the test figures behind Judge Score, Confidence Score and Test Support are recounted from real returned
     outcomes instead of the AI answer key;
   - the language's rules and examples are updated from the returned decisions (meaning-level, never word lists);
   - a new model behind The Judge (another model, or a trained one, trained on another machine if needed).
3. **Automatic gate:** a part of the returned rows is kept back. A new version is used only if it agrees with
   the returned decisions at least as well as the current one, without more false alarms. No person decides.
4. **Switch:** the new version gets the next version number (`The Judge v2`), is written into the register, and
   new rounds start with it. The evidence file of every later delivery names it.
- **Cadence:** decision 7.5 (for example: when 500 new returned rows have arrived, at most once a week, in the
  hours after the nightly restart).
- **Done when:** one returned sheet has gone through intake, recount and gate end to end without a person.

### 5.5 New languages, knowledge and dangerous rows

- Install from the separate copy, merged: language identification; a new language starts with rules built from
  its `knowledge/` folder (meaning-based); documents can be added there by hand or by another system.
- A new language's results are marked "language not yet measured" until returned analysis for it allows the
  gate in 5.4.
- Dangerous-rows report: install with the label "AI assessment, not verified"; its accuracy is measured from
  returned analysis like everything else.
- **Done when:** a sheet in a second language goes from `in/` to `out/` without a person, and the dangerous-rows
  report appears for each German group.

### 5.6 Care and records

- The nightly care job (backup, logs, status report), the update rules in section 3, switch on after power cut.
- Commit the work to Git with a version number (decision 7.6); from then on, every change with its record and
  evidence in the same commit.
- Data handling: client post text never goes into AI coding sessions; maintenance tools print counts only.
- **Done when:** the status report has appeared three mornings in a row and the code is committed.

## 6. Order

| Step | Packages | Depends on |
|---|---|---|
| Now | watch the night (5.3), then commit (5.6) | owner's yes for the commit |
| Next | 5.1 delivery in client format, 5.2 no waiting | — |
| Then | 5.6 nightly care, update rules | owner types the admin password once |
| Then | 5.5 languages, knowledge, dangerous rows | 5.1, 5.2 |
| When analysis comes back | 5.4 learning | decision 7.4 |
| Any time | larger Mac | decision 7.1 |

Each installation follows the same rule as today: built and checked in a separate copy, installed only with
the owner's yes, the worker restarted gracefully, and the result checked on the next finished group.

## 7. Decisions for the owner

1. **Machine:** stay on the 32 GB Mac, or move to 64 GB or more?
2. **Swap target:** "no swap" cannot be promised on 32 GB with this model. What daily amount is acceptable
   (for example under 10 GB a day)?
3. **Speed target:** under 10 s on average, or every row under 10 s? (Now: average 7.4 s; 8% of rows over 10 s.)
4. **Returned analysis:** in what form will it come back (a sheet with `SPOT Result ID` and their final category
   is enough)?
5. **Learning cadence:** how often, and may training use the Mac at night (judging pauses meanwhile)?
6. **Version and commit:** commit now as version 0.6.0?
7. **Delivery unit:** every finished group of 500, or only whole jobs, or both?
8. **Updates:** turn off automatic macOS installation and Ollama app updates (needs the admin password once)?

## 8. Risks

| Risk | Effect | What reduces it |
|---|---|---|
| Swap writing on 32 GB | wear of the Mac's disk; slower rows | guard fix (done), then a cache limit or more memory |
| A macOS or Ollama update at night | the model or server behaves differently | updates off; planned window with the restart check |
| The answer key is AI-made | test figures are not human truth | recount from returned analysis (5.4) |
| Nothing committed | work can be lost; no version to return to | commit (5.6) |
| One Mac, no spare | a hardware fault stops everything | nightly database backup; a second Mac later |
| Post text in AI coding sessions | client data leaves the Mac | counts-only tools; rule in 5.6 |
