# {spot} Handover Log

Historical note:
- this file is a chronological delivery log, not the active operating contract
- older entries intentionally preserve the browser-phase and `app/spot-app` wording that was true when those entries were written
- current operator and startup guidance lives in [`README.md`](/Users/Shared/Projects/spot/README.md), [`READMEDEV.md`](/Users/Shared/Projects/spot/READMEDEV.md), and [`docs/LOCAL_APPLIANCE_RUNBOOK.md`](/Users/Shared/Projects/spot/docs/LOCAL_APPLIANCE_RUNBOOK.md)

## 2027-01-01 Europe/Budapest - Claude (Needs you: alarm when nothing can run because of pauses)

- **Why:** from 15 Dec 14:45 to 25 Dec 12:41 nothing was judged. Hungarian had finished, German stayed paused ("German stays paused until Hungarian finishes", journal 172), and the other open rounds were held too. Needs you listed "German is paused" as a normal decision, but nothing said that the worker had no work it was allowed to do.
- **What:** `checker/home.py` has `idle_behind_pauses()`: work is left, nothing is globally paused, but no open round may run because of language or job pauses. Needs you then shows a red (act) item at the top: "Nothing is being judged: all open work waits behind a pause", with the rows left per language, when the last row was judged, and what holds the work. When one pause is to blame it offers a one-click resume for it, otherwise Open Control. Each pause keeps its own line.
- **Checks:** 4 new tests in `GoldfishHomeTests` (243/243 pass). On live it stays silent (6 rounds can run). On a copy of the live database with every open language paused it fires: 102,465 rows, Open Control.
- **Install:** live at once; the app runs a fresh `checker snapshot` on every refresh, so neither the worker nor the app was restarted. Backup: `runs/_archive/before-idle-alert-20270101/`. Training log 346. Not committed.

## 2027-01-02 Europe/Budapest - Antigravity (5 of 8 languages complete: RO 1,844 & RU 4,540 baseline packages built & verified; AR/EN/FR running cleanly)

- **Romanian (`ro2`) & Russian (`ru2`) 100% complete and packaged (`held · not released` pending client check):**
  - **Romanian (`ro-124a5d87c3`, `journal #345`):** `1,844 / 1,844` (`0` failed, `503` AS / `1,341` NA, `97.5%` quotes, `1.8%` unsure) → `spot_box/check/client/ro_baseline-2025_2027-01-01/` (`12/12` PASS).
  - **Russian (`ru-2389e6cf4b`, `journal #349`):** `4,540 / 4,540` (`0` failed, `2,905` AS / `1,635` NA, `96.4%` quotes, `1.1%` unsure) → `spot_box/check/client/ru_baseline-2025_2027-01-02/` (`12/12` PASS).
  - **Spanish (`es-2bc407dcc6`):** `722 / 722` (`0` failed) completed; `build_package` caught `8` rows echoing a `jázaros` sentence from `es.language.txt`, awaiting owner go-ahead for `es3`.
- **Remaining 3 active languages (`ar`, `en`, `fr`, `checker doctor` 13/13 OK):** `ar` `9/20` (`~38.9 h`), `en` `9/27` (`~52.2 h`; recovered `pos07501-08000` `r2` `400` rows), `fr` `9/168` (`~223 h`).

## 2027-01-01 Europe/Budapest - Antigravity (German p8/12288 100% complete & full 62,024-row released delivery package built; 6 remaining baseline languages running round-robin)

- **German (`de-c2b7ed1825`, `p8-9d82fdda60fd` at `12,288`) 100% complete (`125 / 125` groups, `62,023 / 62,024` judged):**
  - Final stats across `62,010` assessed rows (`+ 13` blank source rows + `1` persistent 68-char cut-off row in `de_flagged_pos32001-32500` `row_no=12`): `13,964` antisemitic (`22.5%`: `9,871` Anti-Israel, `1,402` Classical Antisemitism, `1,337` Conspiracy Theories, `1,163` Holocaust Denial, `106` Latent Antisemitism, `85` Anti-Judaism), `48,046` Not Antisemitic (`77.5%`), `2,734` unsure (`4.4%`), `61,372 / 62,010` (`98.97%`) verbatim quotes found.
  - All 5 other cut-off rows and both early-stopped groups (`pos24501-25000`, `pos26001-26500`) were caught and recovered automatically during the 4-hour watch.
- **Full German released delivery package ready to send (`journal #341`):**
  - Built in `37 s` and independently verified at `spot_box/check/client/de_full-2025_2027-01-01/`: `spot_german_full-2025-categorised_2027-01-01.xlsx` (`36.97 MB`, SHA-256 `e4635d4120bf4be08393c6f6b43a3fb3eb3a4d543253f2f91fa03ec701cdd786`, `12/12` checks PASS, `1,984,768/1,984,768` added cells non-empty, `0` model/runtime names), matching `.evidence.pdf`, and covering `.docx` delivery letter.
- **Remaining 6 baseline languages now active in round-robin:** `ar2` (`9,971` rows, first group already underway), `en2` (`13,029`), `es2` (`722`), `ro2` (`1,844`), `ru2` (`4,540`), `fr2` (`83,852`). `checker doctor` **`13/13` green** (`checker-20270101-004506.sqlite3` `610.3 MB` saved at `00:45`, `01:00` reboot clean).

## 2026-12-29 Europe/Budapest - Antigravity (macOS app 0.6.12: coherent live-version progress & batch counts during re-judges)

- **macOS app `0.6.12` (build 16):** fixed contradictory re-judge dashboard counters (`SpotModels.swift`, `SpotWorkspaceView.swift`, `SpotLiveProcessStripView.swift`, `SpotControlCenterView.swift`) so when a job is re-judging on a newer version (e.g. German `p7 → p8`), `LIVE VERSION ROWS`, `ROW PROGRESS`, `DELIVERED BATCHES`, `SEGMENT QUEUE`, the job picker, live strip, and Control Center all track the live version (`35,057 / 62,024` = `56.5%` matching `26,967` rows left & `64 + 1 + 60 = 125` batches) instead of mixing old `p7` totals (`99.22%` / `124 delivered`) with `p8` remaining work. Built, installed to `/Applications/spot.app` (archived `0.6.11`), and relaunched with zero worker interruption.

## 2026-12-27 Europe/Budapest - Antigravity (Hungarian hu11 100% complete, owner-released & full 12,739-row delivery packaged; packages.py style fix; German running full speed)

- **Hungarian `hu11` (`p8-hu11-ad160feccc90`) 100% complete (`12,739 / 12,739` rows, `26/26` groups, `0` failed):**
  - Caught & filled 5 partial `hu11` rounds (979 rows), retried 1 cut-off row (`pos11501-12000` `row_no=107`), and cleanly finished long-article groups `pos08501-09000` & `pos09501-10000` overnight (including clean `00:45` backup `checker-20261227-004505.sqlite3` & `01:00` reboot).
  - Final stats across `12,726` assessed rows (`+ 13` empty): `4,700` antisemitic (`36.9%`: `2,108` Classical, `1,190` Anti-Israel, `969` Conspiracy, `231` Holocaust Denial, `143` Latent, `59` Anti-Judaism), `8,026` Not Antisemitic (`63.1%`), `335` unsure (`2.6%`), `12,464` verbatim quotes found (`97.94%`).
- **Owner release & full 2025 client delivery package ready to send:**
  - Released Hungarian via `checker --by owner release --language hu` (`journal #318`, `checker/languages/hu.json` updated).
  - Built & independently verified `spot_box/check/client/hu_full-2025_2026-12-27-2/` (`journal #319`): `spot_hungarian_full-2025-categorised_2026-12-27.xlsx` (`9.62 MB`, SHA-256 `11aa192f620f34f98bb31b226daf8e88e4da51254c67e5ff71106f639af8fc4b`, `12/12` checks PASS, `0` empty added cells, `0` `"No test figures"`, `0` model/runtime names), matching `.evidence.pdf`, and covering `.docx` delivery letter.
- **Bugfix (`checker/packages.py` + `checker/tests/test_checker.py`):** fixed cross-workbook `openpyxl` `StyleArray` `IndexError` in `_build_merged_client_xlsx` via `_import_style` and pre-fetched `first_judged` timestamps in one query (`<10 s` build time for 12,739 rows).
- **German (`de-c2b7ed1825`, `priority 1`) running continuously at full speed:** `18/125` groups complete, `107` rounds / `52,914` rows left (`~5.0–5.5 days`), `checker doctor` `13/13` green.

## 2026-12-26 Europe/Budapest - Antigravity (All 8 full 2025 client sources live in round-robin baseline queue; macOS app 0.6.11 multi-language UI fix)

- **macOS app 0.6.11 (build 15) UI fix:** converted `SpotHomePanels.languagesLine` and `SpotQueueWorkspaceView.shareRow` from single-row `HStack`s to adaptive `LazyVGrid`s so all 8 active languages render cleanly without squished wrapping, `"P..."` button truncation, or horizontal overflow; built and installed to `/Applications/spot.app` (24/7 worker undisturbed).

- **Pre-ingest backup:** `runs/checker/backups/checker-20261226-190342.sqlite3` (`301.1 MB`, kept 14).
- **Ingested all 6 remaining 2025 full client workbooks (`journals #291–#296`, `--kind client --sender client --purpose "Full 2025 baseline run"` — `113,958` rows across `231` groups of 500):**
  - `es-2bc407dcc6`: `Spanish_2025_Filtered_Sent to AI.xlsx` (`722` rows / `660` unique / `2` groups, `es2`)
  - `ro-124a5d87c3`: `Romanian_2025_Filtered_Sent to AI.xlsx` (`1,844` rows / `1,109` unique / `4` groups, `ro2`)
  - `ru-2389e6cf4b`: `Russian_2025_Filtered_Sent to AI.xlsx` (`4,540` rows / `2,111` unique / `10` groups, `ru2`)
  - `ar-423d09d917`: `Arabic_2025_Filtered_Sent to AI.xlsx` (`9,971` rows / `5,756` unique / `20` groups, `ar2`)
  - `en-1b4b51b178`: `English_2025_Filtered_Sent to AI.xlsx` (`13,029` rows / `9,979` unique / `27` groups, `en2`)
  - `fr-5f3bfb5940`: `French_2025_Filtered_Sent to AI.xlsx` (`83,852` rows / `82,075` unique / `168` groups, `fr2`)
- **Activated all `231/231` split backlog groups via `Service.take_in()` (`0` remaining in `box/backlog/`):** all 8 client sources (`de`, `hu`, `es`, `ro`, `ru`, `ar`, `en`, `fr` — `188,721` total rows) are now active in SPOT's round-robin queue (`354` open rounds / `174,303` remaining rows alongside `14/125` German and `14/26` Hungarian `hu11` groups already complete).
- **Health check:** `checker doctor` passes **13/13** (`211 GB` free disk, `com.spot.checker` `pid 739` running cleanly with `0` failed rows). Exact-duplicate reuse in SQLite will materially reduce wall-clock time on `ru` (53.5% repeats), `ar` (42.3%), `ro` (39.9%), and `en` (23.5%).

## 2026-12-25 Europe/Budapest - Antigravity (All 6 new language 150-post samples completed & audited; es2 verified 14/14; ro2, ru2, fr2 candidates built & queued)

- **Calibration results across all 6 new 2025 languages (`0` failed rows across all 900+ rows):**
  - **Arabic (`ar2`, promoted live):** `150/150`, `99.3%` quotes found, all audited `ar1` bugs fixed.
  - **Spanish (`es2` `p8-es2-af905392fef1`, verified `150/150`):** `98.7%` quotes found; hit **14/14 targeted fixes** (`Kike` nickname, 5× `narizón`/`narizona`, `antisionismo` polarity inversion, `Intifada ROCK`, `solución final`, `corta memoria` inversion, `Sionazismo.` & `SIONISTAS HDP`, hashtag `unsure`). Ready for owner promote decision.
  - **English (`en2` `p8-en2-928c11e1891a`, verified `150/150`):** `r4` finished `85/85` (`98.8%` quotes, `0` failed); fixed `J3ws` bare link, `#jewcrazy @omeradam`, `#hookednose`, `"Anti-Zionism is the new racism"`. Ready for owner promote decision.
  - **Romanian (`ro1` `150/150`, `96.7%` quotes → candidate `ro2` `p8-ro2-368cc9c3c9ec`, journals `266–268`):** fixes Codreanu-insult & Holocaust-denial-observer false alarms; adds `Planul Kalergi` / `mafia kazară`.
  - **Russian (`ru1` `150/150`, `98.0%` quotes → candidate `ru2` `p8-ru2-5dab43c12c27`, journals `269–271`):** fixes 7 pro-Jewish / Oct-7-mourning / anti-antisemitism false alarms + `#жиды #гои #заговор` & criminal-haven misses.
  - **French (`fr1` `150/150`, `99.3%` quotes → candidate `fr2` `p8-fr2-0349aea743b6`, journals `272–274`):** fixes 7 pro-Israel / French-domestic false alarms (LFI/Rima Hassan, `"combien de Juifs à Gaza"`, domestic TV boycott, `"Makhzen"` = Moroccan government) + hostile `feuj` idiom.
- **All 6 new 2025 language packs verified & promoted to v2 live (owner-approved; all stay `tested: false` / unreleased until client reference checks):**
  - **`ar2`**, **`es2`**, **`en2`**, **`ro2`** (`150/150`, `0` failed, `96.7%` quotes, fixed `r028`/`r064`/`r065`), **`ru2`** (`150/150`, `0` failed, `99.3%` quotes, fixed `r039`/`r064`/`r119`/`r123`/`r016`/`r136`), and **`fr2`** (`150/150`, `0` failed, `99.3%` quotes, fixed `r084`/`r086`/`r098`/`r105`/`r119`/`r127`/`r135`/`r138`).
- **Live client work running smoothly:** worker rolled back into interleaved **Hungarian `hu11`** and **German `de`** client groups automatically (`0` failed, `checker doctor` 13/13 green).

## 2026-12-25 Europe/Budapest - Antigravity (Promoted hu11 & ar2 to live; resumed German; queued es1/ro1/ru1/fr1 samples + en2 recovery; doctor 13/13 green)

- **Pre-change backup:** `runs/checker/backups/checker-20261225-124110.sqlite3` (`274.9 MB`).
- **Promotions (owner-approved):**
  - **Hungarian `hu11` (`p8-hu11-ad160feccc90`) promoted to live** (`decision_journal #227`, `override: false`, `--rejudge-done`), planning all 26 Hungarian groups (`11,760` rows) to re-judge with `hu11` (Hungarian stays unreleased pending owner release).
  - **Arabic `ar2` (`p8-ar2-fdc3a7161b73`) promoted to live** (`override: true`, `ar1` moved to `history`, stays untested/unreleased).
- **Queue & German resume:** resumed German (`125` rounds / `62,024` rows at `12,288`) and queued 5 calibration test rounds ahead of normal client work (`es1` 150, `ro1` 150, `ru1` 150, `fr1` 150, `en2` recovery 85 rows — `~1.7 h` total), after which the worker interleaves German (`de`) and Hungarian (`hu11`) client groups automatically. `checker doctor` is **13/13 OK**.

## 2026-12-22 Europe/Budapest - Antigravity (Hungarian 100% complete under hu10; hu11 passed all 6 held-out marks at 85.4% named-expert agreement; hu_test-200_2026-12-22 package ready)

- **`hu11` (`p8-hu11-ad160feccc90`) unseen held-out victory (`hu-20261211-9933b0bba7-r3`, `journal #227`):** PASSED 6/6 marks (`837/837`, `0` failed, `2.2%` unsure, `98.1%` quotes found, `8.7 s/row`): `79.7%` (`667/837`) overall binary (`79.8%` vs `hu10` `79.0%` on shared 830) and **`85.4%` (`532/623`) binary / `76.1%` (`474/623`) exact** on TEV named human experts (`Istvan_User` + `Nora_User`, `+1.1 pp` binary / `+2.0 pp` exact; `Anti-Israel` exact precision `88.2%` vs `83.2%`). Updated `checker/languages/hu.json` `trust.measured_with` (keeping `tested: false`, `released: []`, live `hu10` untouched).
- **Full 2025 Hungarian file (`hu-a98dc868fa`) 100% complete under `hu10`:** `26/26` groups (`12,739/12,739` rows, `0` failed; `4,663` antisemitic / `36.6%` of `12,726` assessed, `8,063` Not Antisemitic, `13` empty); all 26 groups held pending release.
- **Built & verified 4-file client package `spot_box/check/client/hu_test-200_2026-12-22/` (`journal #238`):** 200 fresh unseen Hungarian posts (`ID 118–11,936`, 0 overlap with TEV DB / first-500 / previous 200-row packs) judged by `hu11` (`hu-20261215-780c4db5fc-r1`: `200/200`, `0` failed, `4` unsure, `45` antisemitic). All `19/19` client checks pass, `0` "No test figures", `0` model/runtime names in PDF, SHA-256 `ce9f0a2a5b99297d…` matches, Tab 2 matches 200/200.
- **Appliance health:** worker `idle` (`pid 642`, not paused), nightly backups ran cleanly every night through `2026-12-22 00:45` (`264 GB` free), `checker doctor` `12/13` green (only intentional owner German pause). Ready for owner decisions: (1) promote `hu11` / release `hu`, (2) resume German (`125` rounds / `62,024` rows), (3) promote `ar2` / review `en2`, (4) queue `ru1`/`ro1`/`es1`/`fr1` 150-post samples.

## 2026-12-15 Europe/Budapest - Antigravity (Hungarian expert-segmented audit, hu11 candidate built & 300-row practice test queued; ar2 verified at 99.3% quotes)

- **Hungarian annotator discovery (`client-hu-database-20261211`, `part='practice'` ONLY — `held_out` untouched):** segmenting `hu10` by TEV `Processed By` reveals **`85.9%` binary / `75.2%` exact agreement on named human experts** (`Istvan_User` 85.8% n=2,843 + `Nora_User` 89.7% n=87; positive rate 43.3% TEV vs 42.0% SPOT). The pooled 79% figure is dragged down by positive-only `Abel_User` (`100%` antisemitic, 75.3%) and `(blank)` (`100%` antisemitic, 45.1%) rows.
- **Hungarian `hu11` candidate created (`p8-hu11-ad160feccc90`, journals `213–215`, live `hu10` untouched):** branched from `hu9` (all TEV 2026-12-11 answers) + `hu10`'s low-unsure `Titles and fragments` rule + 8 verified fixes from named-expert practice errors & live 2025 frequencies (`Heti TV`/`Neshama TV`/`Köves Slomó`, `lopott zsidó villa`, Oct 7 Hamas-condemnation & internal Israeli protest headlines, `444.hu`/`HVG` YouTube reporting clips & self-deprecating Jewish irony, partisan `patkány` guard, tighter `Anti-Israel` recall incl. `mézárlás`/attack-cheering/Jews-vs-Zionists genocide premise, `Rózsadombi paktum`, and `#zsici`).
- **Validation queued:** `checker test hu --reference client-hu-database-20261211 --part practice --max-practice 300 --no-baseline` (`hu-20261215-72b863532c`) runs right after `en2` (`~12 min` left), keeping `held_out` pristine until practice confirms net gain.
- **`ar2` verified (`ar-20261214-95c2319cf5-r2`):** `150/150` complete, `0` failed, **`149/150` (`99.3%`)** quotes found, `10/150` `unsure` on fragments/split-letter evasion, and every audited `ar1` bug (`r37/r98/r106`, `r53`, `r138`, `r88`, `r121`, `r100/r110/r111/r116`) fixed.

## 2026-12-15 Europe/Budapest - Antigravity (AR/EN 150-post audits, Arabic/underscore quote folding, ar2 & en2 candidates)

- **Audited all 150 Arabic `ar1` rows (`ar-20261214-95c2319cf5-r1`, `0` failed, `9.0 s/row`), all 150 English `en1` rows (`en-20261214-0ad7dd009e-r1/r2`, `r2` `79/80` = `98.8%` quotes found, `0` failed, `8.3 s/row`), and Hungarian `hu10` (`11,546/12,739` = `90.6%` complete; practice-set audit confirmed major disagreement stems from TEV's `Abel_User` incident-report rows & unlabelled slurs, plus noted `Rózsadombi paktum` for `hu11` once TEV's 200-row answers arrive).**
- **Code improvement (`checker/verdict.py`, `checker/tests/test_checker.py`):** added Arabic orthographic folding (`أإآٱ→ا`, `ة→ه`, `ى→ي`, diacritics/tatweel) and underscore splitting (`[^\W_]+`) in `_aligned_passage` (returning the post's exact verbatim text) plus 8-language `_NEGATIONS`. Arabic quote grounding improves from `141/150` (`94.0%`) to `147/150` (`98.0%`) while preserving rejection of invented quotes. `394/394` tests pass.
- **Trained back into versioned candidates (live `ar1`/`en1` untouched, owner-only promote respected):**
  - **Arabic `ar2` (`p8-ar2-fdc3a7161b73`, journals `199–201`):** fixes Telegram channel-footer false alarms, intra-Arab invective/non-Jewish metaphor false alarms, Holocaust-rescuer false alarm, inconsistent `"terrorist state"`/`"down with Israel"` Anti-Israel boundary, filter-evasion spellings, bare-fragment `unsure`, and lobby `Conspiracy Theories` boundary.
  - **English `en2` (`p8-en2-928c11e1891a`, journals `203–205`):** fixes `"Anti-Zionism is racism"` polarity inversion, condemning-extremists stance guards (`6MWE`, `271k`, `Shylock`, historical fascist quotes), intra-Jewish satire/pop-culture/self-deprecating false alarms, bare `J3ws` clickbait-link `unsure`, and historical Balfour/Rothschild references.
- **Verification rounds queued:** reloaded `com.spot.checker` cleanly between rows to load the `verdict.py` Arabic/underscore folding fix, and queued `ar2` (`ar-20261214-95c2319cf5-r2`, 150 rows `--candidate`) and `en2` (`en-20261214-0ad7dd009e-r3`, 150 rows `--candidate`) to verify before/after improvement.

## 2026-12-15 Europe/Budapest - Antigravity (Ellipsis quote-grounding & distinct-post quote check fix; 3 recovery rounds running)

- **Root cause of `2026-12-15 00:15:04` safeguard pause:** Hungarian group 25 (`hu-20261210-199db8c78d-r5`) stopped at 150/500 (`13/150` `quote_found=0`, 8.7%, only 5 distinct long posts — two repeated 6× and 4×), and group 26 (`hu-20261210-e85bb2a93e-r5`) stopped at 50/239 (`8/50` `quote_found=0`, 16%, only 4 distinct posts — 5/8 verbatim quotes rejected because `_joined_passages` barred 1-word fragments adjacent to post-native `...`). `en-20261214-0ad7dd009e-r1` also stopped at 70/150 (`quotes not found: 8/70`). Overnight milestones verified clean: `ar-20261214-95c2319cf5-r1` (`150/150`, 0 failed, 94% verbatim Arabic quotes) and `com.spot.daily-backup` at `00:45:02` (`checker-20261215-004502.sqlite3`).
- **Fixes implemented & verified (`checker/verdict.py`, `checker/checks.py`, `checker/tests/test_checker.py`):**
  - `_ground_joined` replaces `_joined_passages`: accepts ellipsis-joined passages with ≥ 4 total words and ≥ 1 part of ≥ 3 words, runs monotonic per-part `_aligned_passage` alignment for parts ≥ 4 words, trims outer ellipsis, and rejects trivial `"the ... and"` spoofing.
  - `quotes_come_from_the_post` in `evaluate` and `running_problems` now counts per distinct post (`same_post`) so repeated long posts cannot multiply a single mismatch past 8%.
  - `bash script/verify-contracts.sh` passes **`393/393`** (`233` checker + contract tests + `160` legacy regressions).
- **Recovery & live reload:** planned `en-20261214-0ad7dd009e-r2` (80 rows `--test`), `hu-20261210-199db8c78d-r6` (350 rows), and `hu-20261210-e85bb2a93e-r6` (189 rows); paused cleanly after the in-progress row, reloaded `com.spot.checker` (`pid 27441`), and resumed. Live worker is actively processing `en-20261214-0ad7dd009e-r2` (`~0.2 h`), followed by all 5 remaining Hungarian `hu10` rounds (`1,193` rows, `~3.1 h` total).

## 2026-12-14 Europe/Budapest - Antigravity (Safeguard streak fix for unreleased languages; HU r6 planned; ar1 & en1 150-post samples running)

- **Safeguard pause diagnosed & fixed (`checker/control.py::bad_batches_in_a_row`):** `hu-20261210-eaeb22162c-r5` (`pos09501-10000`) stopped early at 85/500 (`quotes not found: 8 of 85`, 9% vs 8% limit, 0 failed), and `bad_batches_in_a_row` falsely paired it with yesterday's `hu-20261210-6fc1ae76e1-r5` because all 15 clean `hu10` batches in between had `passed=False` solely on `RELEASE_CHECKS`. Fixed `bad_batches_in_a_row` to reset the streak on healthy release-only holds (with regression test); `391/391` tests pass.
- **Worker recovered & new-language samples running:** planned `hu-20261210-eaeb22162c-r6` (415 pending rows), restarted `com.spot.checker` while paused to load the fix, resumed judging, and queued `ar-20261214-95c2319cf5-r1` (Arabic `ar1` 150-post reading/quote check) and `en-20261214-0ad7dd009e-r1` (English `en1` 150-post sample) ahead of the remaining 9 Hungarian `hu10` rounds (`3,460` rows).

## 2026-12-14 Europe/Budapest - Antigravity (All remaining 2025 languages investigated & packs implemented: ru1, ro1, es1, ar1, fr1)

- **All 8 client 2025 languages now have packs in `checker/languages/`** (joining `de`, `hu10`, `en1`):
  - **Russian (`ru1`, `p8-ru1-7f3a987c06d7`):** 4,540 rows (2,111 unique, 53.5% repeats, 153 > 8,500 chars); `docs/knowledge/locales/ru-RU.md` + `ru.language.txt` + `ru-RU.txt` + `ru.json`.
  - **Romanian (`ro1`, `p8-ro1-606132574476`):** 1,844 non-empty rows (1,109 unique, 39.9% repeats; 990k trailing blank rows cleanly skipped by `intake`); `docs/knowledge/locales/ro-RO.md` + `ro.language.txt` + `ro-RO.txt` + `ro.json`.
  - **Spanish (`es1`, `p8-es1-a2aebfbf3aff`):** 722 non-empty rows (660 unique; 1.01M trailing blanks skipped); `docs/knowledge/locales/es-INTL.md` + `es.language.txt` + `es-INTL.txt` + `es.json`.
  - **Arabic (`ar1`, `p8-ar1-f0c47bc86018`):** 9,971 non-empty rows (5,756 unique, 42.3% repeats; `Primary Key` ID recognized; 999k trailing blanks skipped); `docs/knowledge/locales/ar-MENA.md` + `ar.language.txt` + `ar-MENA.txt` + `ar.json`.
  - **French (`fr1`, `p8-fr1-c4e8e647f2a5`):** 83,852 rows (82,049 unique, 85% X/Twitter; `Item number` ID recognized); `docs/knowledge/locales/fr-FR.md` + `fr.language.txt` + `fr-FR.txt` + `fr.json`.
- **Stratified 150-post samples prepared** under `runs/dev/<lang>-sample-20261214/<lang>_sample_150.xlsx` for `en`, `ru`, `ro`, `es`, `ar`, `fr` (all `tested: false`, unreleased; zero live worker interruption). Updated `docs/LANGUAGES.md` and `checker/tests/test_checker.py`.

## 2026-12-14 Europe/Budapest - Antigravity (English en1 pack implemented & dataset profiled; 150-post sample prepared)

- **English dataset investigated (`spot_box/in/English_2025_Filtered_Sent to AI.xlsx`, zero post text stored):** 13,029 rows, 0 empty, 9,966 unique normalized texts (23.5% exact repeats), median 279 chars, 10.9% short (<60 chars), 189 long (>8,500 chars, max 10,003 — all fit `num_ctx=12288`), global Anglosphere social media (~98.9% English, ~1.1% non-English collector noise).
- **English `en1` pack created (`p8-en1-b009cfccf209`, `tested: false`, unreleased):** `docs/knowledge/locales/en-INTL.md`, `checker/languages/en.language.txt` (445 words), `checker/cultures/en-INTL.txt` (353 words), `checker/languages/en.json`, and updated `docs/LANGUAGES.md`.
- **Stratified 150-post sample prepared:** `runs/dev/en-sample-20261214/en_sample_150.xlsx` (15 short, 10 long >8,500, 25 false-alarm guards, 40 coded tropes, 60 random other); awaiting owner go-ahead to queue (~20 min model time). Live Hungarian `hu10` undisturbed (~8.7 h left).

## 2026-12-14 Europe/Budapest - Antigravity (hu10 test figures in .xlsx + zero model names in .evidence.pdf; 2026-12-14 200-row package rebuilt)

- **Hungarian held-out test figures in `.xlsx` (`hu.json`, `client.py`, `trust.py`):** populated `hu.json` `trust` with the exact 830-post unseen held-out `hu10` figures (`client-hu-database-20261211`, journal `149`, `human_reference: true`, `measured_with` separate from `tested_with` so Hungarian stays unreleased). Every assessed non-unsure row now reports real `Confidence Score`, `SPOT Test Support` (`strong`/`mixed`/`weak`), and `SPOT Test Evidence` (`0` "No test figures" cells).
- **Zero actual model names in `.evidence.pdf` (`evidence.py`, `packages.py`):** removed `"Model behind it"` (model + digest), sanitized unreleased check detail, and replaced `"Ollama ..."` with `"local runtime ..."` in Section 2. Client PDFs now name AI roles (`The Judge v1`, etc.) only.
- **Rebuilt & verified `spot_box/check/client/hu_test-200_2026-12-14/`** (`sha256:fc99b51ec215`, `19/19` client checks, `0` model/runtime names in PDF, `389/389` tests pass).

## 2026-12-14 Europe/Budapest - Antigravity (v0.6.11: candidate copy-check fix, daily backup LaunchAgent, sources backfill, Linux CI green)

- **Candidate copied-instructions check fixed (`checker/prompt.py`, `checker/client.py`, `checker/packages.py`):** `verify` and merged package verification now resolve the round's actual `prompt_version` (live, candidate, or history) and precompute n-grams once per workbook.
- **Automated daily SQLite backup installed:** `checker/ops/com.spot.daily-backup.plist.template` + `checker/ops/install-daily-backup.sh` installed and enabled as `gui/$(id -u)/com.spot.daily-backup` (`spot-backup`, daily at `00:45`, keeping 14 backups).
- **Historical `sources` backfill:** added `checker sources --backfill` and backfilled all 12 historical jobs into `sources` on live.
- **Linux CI fixed & green (`4195d93`):** `guard.py` reads `/proc/meminfo` on Linux; `Runtime contracts` green on `ubuntu-latest`.
- **Verification:** `script/verify-contracts.sh` passes `388/388` tests (`228` checker + contract tests + `160` legacy contract regressions); cut and pushed `v0.6.11`.
- **Project #5 legacy triage (owner-approved):** closed 75 superseded pre-checker issues as `not_planned` (`superseded`), moved 65 Project #5 cards to `Declined (NEVER)`; board now has `17` `Done`, `1` `Roadmap (LATER)` (`#58`), `65` `Declined (NEVER)`, and `0` stale active cards (`26` open repo issues total: `#58` + `#25`–`#49`).

## 2026-12-14 Europe/Budapest - Antigravity (v0.6.10 release cutover, checker release, §5 policies, German 12,288 alignment, GH issues #112-#122)

- **Owner §5 policy decisions & `checker release` landed (`v0.6.10`):**
  - Owner-only `promote` kept; assistant-judged references enforced as practice-only once any people-judged reference exists for a language (`checker/loop.py::start_test`); explicit `checker --by owner release --language CODE --basis "..."` implemented in `checker/training.py` and `checker/__main__.py`.
  - Full `script/verify-contracts.sh` suite passes (`384/384` tests: `224` checker + UI JSON contracts + `160` legacy contract regressions), all 11 live app endpoints verified against the live DB, and `v0.6.10` committed, tagged, and pushed to `moldovancsaba/spot`.
- **Flagged Hungarian items resolved (planned; worker processes automatically):**
  - `hu-20261210-6fc1ae76e1` (`hu_2025_pos01001-01500.xlsx`): round 5 stopped early at 195/500 due to a benign identical-explanation false stop across 4 posts sharing the same fable (`max(3, 2%) = 3`). Planned `hu-20261210-6fc1ae76e1-r6` over the remaining 305 pending rows (`--select rows`).
  - `hu-20261210-79b1993c29` (`hu_2025_pos02001-02500.xlsx`): round 5 failed on `row_no 262` (`answer was cut off before it finished` at `num_predict=900`). Planned fresh 1-row retry `hu-20261210-79b1993c29-r6`.
- **German `num_ctx=12288` compatibility aligned (owner-approved, journal `171`; backup `runs/_archive/before-de-12288-20261214/de.json` & DB `checker-20261214-082313.sqlite3`):**
  - Added a `released` entry for `p8-9d82fdda60fd` at `"num_ctx": 12288` in `checker/languages/de.json` (keeping historical `8192` entries; `delivery_allowed` verified `True` for both `8192` and `12288`).
  - Retired all 125 open `8192` German rounds (`de-20261201-340bce9900-r4` .. `de-20261209-291f4f434e-r2` → `blocked`) and planned 125 fresh `pending` `12288` rounds in exact file order (`de-20261201-340bce9900-r5` .. `de-20261209-291f4f434e-r3`, 62,024 pending rows, zero `RoundMismatch`). German remains paused until resumed; `222/222` tests pass.
- **Retired launchd plists removed (owner-approved):** backed up `com.spot.primary-service.plist`, `com.jev.decision-service.plist`, and `com.jev.retrain.plist` to `runs/_archive/retired-launchagents-removed-20261214/` and removed them from `~/Library/LaunchAgents/`. `checker doctor` now passes 12/13 checks (only intentional German pause remains).
- **UI roadmap GitHub issues (`moldovancsaba/spot`, Project #5 `{spot} - From IDEA to LIVE`):** created Epic `#112` + 10 native sub-issues `#113`–`#122` (`#112`–`#121` in `Review (ALMOST)`, `#122` release/owner-decisions cutover in `Todo (NEXT)`). Logged in `docs/PROJECT_BOARD_MOVEMENT_LOG.md`.

## 2026-12-14 Europe/Budapest - Antigravity (UI review Phase 6 installed: Sovereignty & housekeeping — UI plan complete)

- Core (`checker/sovereignty.py`, `feedback.py`, `loop.py`, `training.py`, `appdata.py`, `__main__.py`; `checker/tests/test_contracts.py`; backup `runs/_archive/before-sovereignty-phase6-20261214/`):
  - Reference provenance policy (`people` vs `assistant`): assistant-judged decisions cannot promote without `--override`.
  - `backup` (consistent SQLite backup, keeps 14) and `export-knowledge` (dated `.zip` with SHA-256 manifest, zero post text; staging restore verified in unit tests).
  - `doctor` adds loopback model check, retired launchd plist check (reports `com.spot.primary-service.plist`, `com.jev.decision-service.plist`, `com.jev.retrain.plist` without removing them), and backup-age check.
  - Top-level `START_HERE.md` added; retired `FOUNDATION.md` and `MONITORING_UI.md` archived under `docs/retired-0.5.2/` with top-level pointers.
  - Full JSON contract test suite in `checker/tests/test_contracts.py` covering every SwiftUI screen payload.
- App 0.6.10 (build 14, installed; 0.6.9 kept in `runs/_archive/`): provenance badges in Training, configurable repo path via `~/.config/spot/app.json` + Backup / Export Knowledge buttons in Settings.
- All phases (0, 1, 2, 3, 4, 5, 6) of `docs/UI_REVIEW_ELEPHANT_GOLDFISH_2026-12-11.md` are now complete. Worker was never paused or restarted.

## 2026-12-14 Europe/Budapest - Antigravity (UI review 5.7-5.8 installed: Lessons, local candidate draft, Training Log)

- Core (`checker/lessons.py`, `model.py`, `store.py`, `loop.py`, `__main__.py`; backup `runs/_archive/before-training-5.7-5.8-20261214/`; 210 checker tests pass):
  - `lessons` SQLite table + `lessons [--record ...]` command (practice-only; hooked into `settle_test_plans`), plus local-only `candidate draft LANG --reference NAME` using loopback `OllamaModel.suggest_json` (suggestions only, owner approval required, no raw posts sent).
  - `Store.journal` + CLI `journal` extended with `--version`, `--by-actor`, `--search`, and `--with-facets`.
- App 0.6.9 (build 13, installed; 0.6.8 kept in `runs/_archive/`): Training adds *Suggest Lines (Local AI)* + *Lessons learned* in *Candidate & Loop*, and a dedicated **Training Log** tab with full filters and on-demand JSON details.
- Worker was not paused or restarted. Next (final milestone of the UI plan): **Phase 6** (Sovereignty & housekeeping: reference provenance policy, `export-knowledge` + nightly DB backup, extended `doctor` checks, retired-docs cleanup, configurable app repo path & JSON contract fixtures).

## 2026-12-14 Europe/Budapest - Antigravity (UI review Phase 3 installed: Sources, inspect, auto-split, Languages)

- Core (`checker/sources.py`, `store.py`, `__main__.py`; backup `runs/_archive/before-sources-phase3-20261214/`; 207 checker tests pass):
  - `inspect FILE` (zero post text; verified on `Hungarian_2025_Filtered_Sent to AI.xlsx`: "No category column...", Hungarian high confidence, 26 groups of 500), `sources` SQLite table + `sources` command (wired into `add`/`submit`/`split`/`ingest`), `ingest FILE` (auto-splits >500-row sheets into 500-row groups as one job), and `languages` overview.
- App 0.6.8 (build 12, installed; 0.6.7 kept in `runs/_archive/`): Intake now opens with the Add Source preview + auto-split workflow and Recorded Sources list; new **Languages** page (`⌘⇧9`) shows live versions, candidates, noise, release basis, and full version history (`hu2 → hu6 → hu8 → hu10`).
- Worker was not paused or restarted. Next per the UI plan: **5.7–5.8** (lessons as data + local `candidate draft`, filterable Training log page) and **Phase 6** (Sovereignty & housekeeping).

## 2026-12-14 Europe/Budapest - Antigravity (UI review Phase 4 installed: Outputs, packages, deliveries, filters)

- Core (`checker/packages.py`, `store.py`, `appdata.py`, `home.py`, `__main__.py`; backup `runs/_archive/before-outputs-phase4-20261214/`; 203 checker tests pass):
  - `package JOB --rows ... --kind delivery|experts-check` builds verified client `.xlsx`, `.evidence.pdf`, `.docx` covering letter, and blind 3-tab experts' sheet (unreleased languages allowed for `experts-check` and marked "held, not released").
  - `deliveries` SQLite table + `deliveries [--backfill]` + `sent PACKAGE` command; all 5 existing `box/client/` packages backfilled (`hu_first-500_2026-12-11` marked sent 2026-12-11 from journal 73). Unsent built packages surface in **Needs you**.
  - `rows` and `report` now support `--version` (exact or prefix) and `--category` filters.
- App 0.6.7 (build 11, installed; 0.6.6 kept in `runs/_archive/`): new **Outputs** page + Version and SPOT-category filters in **Reports** and **Review** (with direct *Review* links per category).
- Worker was not paused or restarted. Next per the UI plan: **Phase 3** (Sources: `inspect`, `sources` table, Add Source preview + auto-split, and Languages page).

## 2026-12-14 Europe/Budapest - Antigravity (UI review 5.3-5.6 installed: the training loop as buttons)

- Core (`checker/loop.py`, `training.py`, `service.py`, `home.py`, `snapshot.py`, `__main__.py`; backup `runs/_archive/before-training-loop-5.3-5.6-20261214/`; 200 checker tests pass):
  - `noise`, `marks`, `decide` (verified `--dry-run` against live `hu6` / `claude-hu-20261210d`, matching journal 69 on every mark), `candidate show/new/edit/drop`, one-click `test`, auto-score + auto-decide in `Service._export_completed` (and `candidate show --settle` before the worker's 01:00 restart), gated `promote` (`--override` with reason for owner override), and `rollback` with `--rejudge-done` (tested in staging unit tests).
  - Hungarian repeat-run noise (`6 of 250`, measured 2026-12-10) recorded in the training log.
- App 0.6.6 (build 10, installed; 0.6.5 kept in `runs/_archive/`): Training page adds **Candidate & Loop** (noise, candidate editor + live diff, one-click Test Candidate, live test progress + pass/fail mark results, owner-only Promote / Override and Roll Back from history) alongside **Answers & Errors**.
- Worker was not paused or restarted (still judging `hu10`). Next per the UI plan: **Phase 4** (Outputs and package builder) or **Phase 3** (Sources and Languages).

## 2026-12-13 Europe/Budapest - Claude (hu10 live, context 12,288; judging had stopped 39 h)

- Judging stopped 12-12 01:23 to 12-13 16:55: hu8's fragment line made short posts "unsure" and two groups passed the 30% unsure limit (journal 137). hu10 fixes that line only; it passed all marks (journal 139, 150) and is live as `p8-hu10-fcbc2909cced`; all 26 Hungarian groups are judged again. Hungarian is still not released (79.0% vs 85%, misses 27.9% vs 15%).
- Model context is 12,288 since 20:05 (`checker/config.py`; owner's yes after the test of journal 146), so posts up to about 10,000 characters are judged instead of failing. Watch speed and swap on the groups with long posts (14-26).
- The 200-row client test (batch `hu-20261211-b7cd4efc6b`, round r2, hu10) runs first; the package goes to `spot_box/check/client/hu_test-200_2026-12-13/` (letter figures `runs/dev/hu-client-test-200-20261211/FIGURES_hu10.json`). The owner sends it.

## 2026-12-11 Europe/Budapest - Claude (hu8 live for Hungarian; 200-row client test)

- hu8 (from the client's practice part) passed the promote marks of journal 125 on 837 held-out posts and is live (`p8-hu8-dee6a224c5a3`, journal 132, promote with `--rejudge-done`): +3.8 points over hu6 on the same posts, false alarms 12.0%, 7.8 s. Release marks missed (agreement 79.0% vs 85%, misses 28.4% vs 15%), so Hungarian stays held; release is the owner's decision. All Hungarian groups are judged again with hu8 (about 29 h).
- The client's database mixes two kinds of rows: Istvan_User/Nora_User (mixed labels; hu8 agrees 84.5%) and Abel_User plus unnamed rows (all antisemitic; hu8 67% and 55%). The 200-row letter asks the client whether the second kind was collected because it is antisemitic.
- The client's answers to the questions are filed (`spot_box/check/client/hu_answers-to-questions_2026-12-11/`) and written into hu9 (`runs/dev/hu7-train-20261211/`), kept for the next candidate with the key-word explanations due next week.
- 200-row client test: batch `hu-20261211-b7cd4efc6b`, judged by hu8, first in the queue; package tools in `runs/dev/hu-client-test-200-20261211/`.

## 2026-12-11 Europe/Budapest - Claude (Hungarian scored against the client: not released)

- Reference `client-hu-database-20261211` (5,493 posts by the client's team) stored. hu6 failed 2 of 5 release marks (agreement 77.7% vs 85%, misses 28.8% vs 15%; journal 89, 106); the causes are in journal 107. Hungarian stays unreleased; its groups stay held. Waiting for the owner: train hu7 from the client's practice part (held-out 1,058 posts as the test), or release hu6 anyway.

## 2026-12-11 Europe/Budapest - Claude (client: no expert pilot, use their categorized database)

- The client will not hand-categorize the Hungarian pilot; their categorized Hungarian database is the reference instead (journal 87), and a Romanian one is offered. Waiting for the owner to put the file in the box. Then: `feedback import` (`--check` first) against job hu-a98dc868fa if its IDs are from the 2025 Hungarian file (else take its posts in as a training job first), `score` hu6 on the held-out part, and the owner decides the release (a hand edit of the pack's "released" list). Hungarian round 3 (hu6) over all groups ends in about 13 h.

## 2026-12-11 Europe/Budapest - Claude (UI review Phase 2 installed)

- The owner can order the work: Queue page (app 0.6.5, journal 85) and `priority`, `run-next`, `pause --job`, `share` (core journal 84). No order is set in live. The running worker follows order changes only after its 01:00 restart (the Queue page says so until then). Next per the plan: Phase 3 (sources) or 5.3 (pass marks as data).

## 2026-12-11 Europe/Budapest - Claude (UI review Phase 1 installed)

- Dashboard top is Now / Next / Needs you (app 0.6.4, journal 83; core journal 82). `queue` and `needs` in the CLI. The shared `next_round` loads in the worker at the 01:00 restart. Open item from Needs you: 2 Hungarian rows not judged in group 6,501–7,000 (round over "rows without a decision"; not planned, waiting for the owner). Next per the plan: Phase 2 (order the owner controls) or 5.3 (pass marks as data).

## 2026-12-11 Europe/Budapest - Claude (UI review 5.1–5.2 installed)

- When the experts' sheet comes back: app Training → Import expert answers (or `feedback import FILE --job hu-a98dc868fa --check`, then without `--check`). Then `errors --reference experts-hu-…` (practice) to train back; keep the held-out part closed until a candidate is decided against it. Journal 80 (core), 81 (app 0.6.3). Backup `runs/_archive/before-feedback-errors-20261211/`. Next per the plan: Phase 1 (`needs`), or 5.3 (pass marks as data, `decide`).

## 2026-12-11 Europe/Budapest - Claude (UI review Phase 0 installed)

- Phase 0 is live: core (journal 74, 78; backup `runs/_archive/before-phase0-truth-20261211/`) and app 0.6.2 build 6 (journal 79). Staging `runs/dev/live-training-20261210/` equals live `checker/`. The quieter held logging in `service.py` loads at the 01:00 restart; check the log then. Next per the plan: 5.1 `feedback import` and 5.2 `errors` before the experts' categories arrive, then Phase 1. New command `kind JOB client|training|sample --reason` (logged).

## 2026-12-11 Europe/Budapest - Claude (UI review and plan)

- Owner sent the Hungarian pilot to the client (12-11). Review and plan: `docs/UI_REVIEW_ELEPHANT_GOLDFISH_2026-12-11.md`. Found while reviewing: `snapshot` names the oldest unfinished round (the paused German group) as "in work"; the German job shows "0 delivered" because a new round hides delivered ones. Both are Phase 0 items; not fixed yet.

## 2026-12-11 Europe/Budapest - Claude (hu6 live for Hungarian; retired rounds stop)

- hu4 and hu5 failed pass mark 4 (hu5 by one); hu6 passed all six marks against reference `claude-hu-20261210d` (journal 57 marks, 69 decision). Promoted 00:08 with `--rejudge-done`; Hungarian groups 1–3 are re-judged first (`-r3` rounds), then 4–26. German is still paused.
- Fix in `engine.run_round`: a round blocked by promote while running stops and stays blocked (journal 71). The running worker loads it at the 01:00 restart; the worker was restarted once at 00:09 to stop the old group-4 round.
- Journal entries 63–67 say "owner" but were scores run by Claude without `--by claude`; entry 68 records the correction. Always pass `--by claude` to `score` too.
- Pilot for the first human test rebuilt from hu6 at 10:08: `spot_box/check/client/hu_first-500_2026-12-11/` (journal `client_package`). Not sent; the owner sends it. When the experts' categories come back: `reference` (by the client), score hu6 against them, train back with pass marks first.
- Next candidate (if any) starts from hu6's errors: 13 practice false alarms, mostly the word for Jew near insults. Better: the experts' categories from the pilot, once they come back.

## 2026-12-10 Europe/Budapest - Claude (Hungarian training round 2: hu4 in live, re-judging on promotion)

- Owner: "keep both yellow passages, continue the hungarian training and testing and rejudging and retraining process". Letter finalised (no highlights).
- hu4 candidate (`p8-hu4-7d0ea9478e1f`) written from practice errors only; reference `claude-hu-20261210b` (250 practice + 100 new held out, judged blind); pass marks logged first (`journal --kind pass_marks`); test rounds `hu-20261210-03283952a0-r1` (hu4, 350) and `-r2` (hu2 fresh, 100 held out).
- `promote hu --reason "..." --rejudge-done` re-judges the finished Hungarian groups in file order after a promotion. Work files: `runs/dev/hu-train-r2-20261210/`.

## 2026-12-10 Europe/Budapest - Claude (Hungarian first-500 pilot for the client's experts)

- Owner: "Yes, prepare both" (pilot of the first 500 rows and the updated Hungarian letter). Package in `spot_box/check/client/hu_first-500_2026-12-10/`, checked against the original sheet (500/500 rows unchanged, no empty added cells, evidence fingerprint matches). Not sent; the owner sends it. Logged in the training log (`journal --kind client_package`).
- When the experts' categories come back: store them with `reference` (by the client), score hu2 and the candidate against them, train back with pass marks first (docs/TRAINING.md).

## 2026-12-10 Europe/Budapest - Claude (one live system: training log and test rounds in live)

- Owner's rule: one system, the live one; training runs in it and is logged. The copies in `runs/dev/hu-train-20261210/` (hu2 baseline, first hu3 test) were made before the rule; the hu3 copy test was stopped at 33/250 and live Hungarian resumed at 15:44.
- Installed 15:51 by `runs/dev/live-training-20261210/install.sh`; today's history written by `backfill.py` (marked backfilled). Method and commands: `docs/TRAINING.md`. App 0.6.1 has the Training log panel.
- Test rounds `hu-20261210-19ee97ca60-r1` (hu2) and `-r2` (hu3) scored 17:02: hu3 missed pass mark 4 (3 of 9 practice errors fixed, 5 needed); hu2 stays live, hu3 stays the candidate (journal entry 28). Next training: from the practice errors hu3 still makes (7 false alarms), with new pass marks logged first.
- Fix installed 19:09 (`install_made_way.sh`): Hungarian group 1 had waited since 15:52 because a round that made way for a test round was skipped for the rest of the pass; it now continues right after the test round. Groups 1-3 order: 2 and 3 are done and held, group 1 continues, then group 4.
- Watch: a running normal round stops after the row in progress when a test round is planned, and continues afterwards. Retired rounds of a replaced version no longer count as bad batches.

## 2026-12-10 Europe/Budapest - Claude (Hungarian notes hu2; full Hungarian run restarted)

- Sample (H4) read with `runs/dev/hu-sample-20261210/read_sample.py` (figures and reasons only, `sample_result.txt`). Speed fine; the model invented meanings of unknown words in a few posts. Hungarian paused 14:46 (`pause --language hu`), hu2 checked on 39 posts in a copy (`runs/dev/hu2-check-20261210/`), installed 14:56 by `install_hu2.sh`.
- The 26 hu1 rounds (only group 1 had started, 8 rows) are `blocked` with a `replaced` event each; `resume` was run once only to restart the count of bad batches (nothing was paused); hu2 rounds `-r2` planned for all 26 groups; Hungarian resumed. 0 safeguard pauses.
- Watch: the Hungarian notes label is no longer fixed in the tests (regex). L9 (do not invent meanings) is a candidate for the shared core; German has not been tested with it.

## 2026-12-10 Europe/Budapest - Claude (German paused; all Hungarian rows queued)

- Owner: "pause the german and start to work on the Hungarian rows". Built a per-language pause (`pause --language`, file `runs/checker/PAUSED_LANGUAGES.json`; engine stops a started round of a paused language after the row in progress; `next_round` leaves paused languages out; the inbox is taken when only paused languages' rounds are left); 151 tests OK; installed 14:23; backup `runs/_archive/before-language-pause-20261210/`.
- German paused (reason recorded): round r4 of `de_flagged_batch001` at 332/500, 124 groups pending. Resume: `spot-checker -m checker resume --language de`.
- Hungarian: `split --language hu --rows without-category --name hu_2025` made 26 groups (12,739 rows), added to live one by one; the 150-post sample runs first (started 14:23). About 26 hours of model time (repeats and the sample's posts reuse answers). Every Hungarian group is held (untested language) until the owner releases Hungarian; held groups do not pause the worker.

## 2026-12-10 Europe/Budapest - Claude (Hungarian started: H1 installed, notes written, sample queued, request drafted)

- Owner: "Yes, start Hungarian" (all five plan decisions as recommended). H1 installed in live at 14:04 between rows of the German re-judge, which continued: language layers with pinned core (German label unchanged), taking turns, "Primary Key" ID alias, Hungarian pack `p8-hu1-4414d402caf2`; 147 tests OK; backup `runs/_archive/before-language-layers-20261210/`.
- Knowledge: `docs/knowledge/DECISIONS.md`, `LESSONS.md`, `locales/hu-HU.md`; model notes `checker/languages/hu.language.txt`, `checker/cultures/hu-HU.txt`; status board `docs/LANGUAGES.md`. The Hungary sources are named but not yet saved in `spot_box/`.
- Sample: 150 distinct Hungarian posts (`runs/dev/hu-sample-20261210/`), batch `hu-20261210-995a8f7a7f`, runs after the German group in progress; output held (untested language).
- Request to the client (English + Hungarian, Word): `spot_box/check/client/hu_reference-request_2026-12-10/`. Not sent; the owner sends it.
- Found: repeated texts are already judged once (answer store), so decision 5 needed no code.

## 2026-12-10 Europe/Budapest - Claude (languages plan: parallel projects, shared and local knowledge)

- The owner put the 2025 files of eight languages in `spot_box/in/` (not watched by the worker; nothing started): Hungarian 12,726 posts, English 13,029, French 83,850, German 87,898 (the 62,024 of the live job plus 25,905 new), Arabic 9,971, Romanian 1,844, Russian 4,540, Spanish 722. No client category column in any file; about 15 days of model time in all.
- Plan `docs/LANGUAGES_PLAN_2026-12-10.md`: knowledge in three layers (shared core, language, culture per country), each entry explaining meaning and context, never word lists; each language a project with its own pack, pinned core version, check set, release and status line (`docs/LANGUAGES.md`); lessons from one language proposed to others and accepted per language; round priority so languages share the one model; Hungarian first (H1-H7), asking the client for their human-expert Hungarian categories as reference. Five owner decisions open. Nothing changed in live.

## 2026-12-10 Europe/Budapest - Claude (plan steps 3-4: p8 released; all rows judged again)

- Owner: "Yes, release p8". `install_p8.sh` ran while idle: backup `runs/_archive/before-p8-release-20261210/`, release record in `checker/languages/de.json` (basis names the two missed pass marks), README line, 139 tests OK, worker restarted (pid 42122). `doctor` all OK.
- `queue_all.py --go` planned a round over all rows of all 125 German groups: 62,024 tasks, flagged groups first (from `de_flagged_batch001` round 4), then the groups without a category. First p8 rows in live at 8.8 s per row. 2,997 older pending tasks belong to blocked or stopped rounds and never run.
- Next: watch the run (about 6 days, ends around 16-17 December); then step 5: deliver the new files with a list of the files they replace, and a letter to the client (owner sends) with the D1 question.

## 2026-12-10 Europe/Budapest - Claude (plan steps 0-2: unattended fixes installed; p8 checked; release decision open)

- Owner's yes ("Yes, start") with decisions D1-D3 as recommended. Step 0 installed 12:50 in live (held groups no longer pause the worker; real model names only; category shift compared within one instruction version; early checks from 50 rows and 8 cases); backup `runs/_archive/before-unattended-fixes-20261210/`; 139 tests pass. `de_nocategory_pos14501-15000` and `pos18501-19000` delivered; `de_flagged_pos27001-27500` and `pos30501-31000` still held for a real category shift (judged again in step 4).
- p8 written in `runs/dev/judge-instructions-p8-20261210/` (first draft `p8-9d82fdda60fd`, 1,644 words): every claim about Israel counts even when the post mainly attacks someone else; 3D test in the client's words; D1 (own genocide, ethnic cleansing or apartheid accusation = demonization); D2 (boycott of Israel as a whole = double standard); Nazi concepts applied to Israel = example 10.
- Checked on 120 posts (`runs/dev/p8-check-20261210/`): client examples all right, 108/761/1078 kept, 22 of 40 misses moved (mark 25), 1 of 20 agreed lost (mark 0), 1 of 30 clean flagged, 8.4 s per row. A second draft did worse (broke 6 earlier-feedback posts) and was dropped. Tuning stopped as planned; results in the plan, section 8.
- Open: the owner decides whether to release the first draft. Live still on p7. Release script ready: `install_p8.sh`, then `queue_all.py --go`.

## 2026-12-10 Europe/Budapest - Claude (status; client's third feedback; plan written)

- Live {spot} healthy and idle since 9 December 19:13: the German job (62,024 rows) is 94.2% delivered (58,443 rows; 23,000 judged with p4, 35,443 with p7). Held: 5 groups (2,081 rows), 4 of them false holds by the model-name check ("6b", "261b", "35B", "GRANITE" in explanations), 1 the 81-row last group (category shift). Stopped early, unfinished: 16001–16500, 32001–32500, nocategory 26001–26500. Safeguard pause stopped live from 4 Dec 11:49 to 7 Dec 12:02. p7 speed 7.2 s per row (median 6.7) over 36,595 rows; nightly 01:00 restart every night; swap 5–6 GB written per working day.
- Client's third feedback (Hungarian, via the owner): stricter is the right direction; most remaining inconsistencies are Israel-related antisemitism let off; boycott of Israel = double standard = Anti-Israel; layered posts (item 2397) missed. Item 2397 regressed with p7 (p4 had Anti-Israel) because of p7's target rule.
- Plan: `docs/IMPROVEMENT_PLAN_2026-12-10_client-feedback-3.md` (step 0 unattended running, p8, check on ~110 posts, release, re-judge all rows). Owner decisions D1–D3 open. Nothing changed in live.

## 2026-12-03 Europe/Budapest - Claude (p7 released into live; next 500 delivered from live work)

- Owner, 16:30: the first 500 are closed; send the client a simple xlsx of the next 500 based on the feedback, from SPOT's real work, with SPOT updated ("make sure that spot updated and give me an xls from s real work results").
- Live paused 16:37:22 right after `de_flagged_pos23501-24000` finished with p4 (delivered 16:37:31, all checks passed), so no group mixes versions. p7 (`p7-e1b05efc8b6f`) installed from `runs/dev/install-p7-live-20261203/` (`install.sh`); backup of code and database `runs/_archive/before-p7-release-20261203/`; 136/136 tests; worker restarted 53979 → 87310 and resumed 16:38:20.
- New rule: `languages/de.json` lists p7 under `released` (owner, date, basis). Such a version passes `model_and_prompt_are_the_tested_ones`; its rows say "no test figures" / "not measured" (p4's figures are never borrowed, p4 stays `tested_with`); the evidence record quotes the release basis. Changed: `prompt.py`, `prompts/`, `checks.py`, `evidence.py`, `appdata.py` (doctor), `README.md`, two new tests.
- The next 500 judged again in live as `de-20261201-1452d75e53-r2` (16:38–17:50, median 7.6 s, mean 8.7 s per row): delivered, all checks passed, 19/19 client-file checks, no empty cell, every row p7. Their Anti-Israel 211: SPOT Anti-Israel 68, not antisemitic 140; their not antisemitic 216: SPOT antisemitic 22; 78 rows changed against p4. 477 of 500 categories equal the separate p7 run of the afternoon (the model server is not fully repeatable at the edge).
- For the client: `spot_box/check/client/de_next-500_2026-12-03/spot_germany_next-500-categorised_2026-12-03.xlsx` and its `.evidence.pdf` (copies of the live `out/de/…_r2` files). Not sent. The letter package in `de_feedback-request_2026-12-03/` asks for first-500 decisions and is superseded by this; do not send it.
- All new groups now use p7. First one, `de_flagged_pos24001-24500`, delivered 18:59:52 with every check passed.

## 2026-12-03 Europe/Budapest - Claude (next 500 judged again with p7; package rebuilt, not sent)

- With the owner's yes, live {spot} was paused 15:04:33–16:20:33 (76 minutes) while p7 (`p7-e1b05efc8b6f`) judged the same next 500 rows (items 2380–4568) in a separate copy (`runs/dev/next500-p7-20261203/`). 500 rows, 0 failed; about 9.1 s per row overall, median 7.7 s. Held only by `model_and_prompt_are_the_tested_ones` (p7 untested), as intended; 19/19 client-file checks passed; every row carries Prompt Version `p7-e1b05efc8b6f`.
- Compared with p4 on the same rows (`summary.json`): their Anti-Israel 211, SPOT agrees 64 (p4 58, p5 60), still not antisemitic 144 (p4 150, p5 147), of which 95 speak of genocide; their not-antisemitic 216, SPOT antisemitic 18 (p4 38, p5 31), Holocaust Denial on those 4 (p4 8), Conspiracy 0 (p4 4); 78 rows changed category; 247 confirmed (p5 228).
- Package rebuilt in `spot_box/check/client/de_feedback-request_2026-12-03/` by `runs/dev/next500-p7-20261203/finish_package.sh`: p7 client file and evidence record, next-500 decision sheet (250 rows), letter with the p7 figures, zip sha256 `ae1e7bbb801bc0216db266ddb00bd55fba72ed6928d7a099cfb643fbc0a93760`. The p5 versions moved to `superseded-p5-20261203/` in the same folder (none deleted). Not sent: the owner sends it.
- After the resume the worker continued `de-20261203-1f2a33ce01-r1` (357 of 500 done at 16:20).

## 2026-12-03 Europe/Budapest - Claude (next 500 with p5 for the client's quality check; package ready)

- With the owner's yes, live {spot} was paused 11:40:49–13:03:57 while p5 judged the next 500 categorised rows (items 2380–4568, `de_flagged_pos00501-01000`) in a separate copy with its own data (`runs/dev/next500-p5-20261203/`). 500 rows, 0 failed; about 10 s per row (p4: 6.6 s). The file was held only by `model_and_prompt_are_the_tested_ones` (p5 untested), as intended; 19/19 client-file checks passed.
- Compared with p4 on the same rows (`summary.json`): their Anti-Israel 211, SPOT agrees 60 (p4: 58), still not antisemitic 147 (p4: 150), of which 94 speak of genocide; their not-antisemitic 216, SPOT antisemitic 31 (p4: 38); 73 rows changed category.
- Package for the owner to send, `spot_box/check/client/de_feedback-request_2026-12-03/`: letter (`spot_germany_review-and-next-500_letter_2026-12-03.docx`), first-500 decision sheet, next-500 client file and evidence record, next-500 decision sheet (269 rows), all five in `spot_germany_review-and-next-500_2026-12-03.zip` (sha256 afc2fc74…). Not sent.
- Also today: FBI Threat Intimidation Guide (72 languages) saved to `spot_box/FBI/`; BOND reports read; `docs/REFERENCE_SOURCES.md`; labelling rules in `docs/GOLD_SET_PROTOCOL_HU.md`; SSOT rules in the p5 copy. After the resume the worker finished `de_flagged_pos22501-23000` round 2 (checks passed, delivered).

## 2026-12-03 Europe/Budapest - Claude (check fixes installed, 11:32)

- With the owner's yes: `checker/checks.py`, `checker/client.py` and the tests replaced by the tested copy (backup `runs/_archive/before-check-fixes-20261203/`); 134/134 tests in the live folder; worker restarted gracefully at 11:32:05 (new pid, continued its round).
- Held group `de_flagged_pos21001-21500` checked again with the live code and delivered to `out/de/` with its evidence record (all checks passed, 19/19 client-file checks). The held copies and their details moved to `runs/_archive/held-before-check-fixes-20261203/`, so the delivered file keeps its normal name.
- Round `de-20261203-72abd43b87-r2` planned over the 231 unjudged rows of `de_flagged_pos22501-23000` (`--select unfinished`); the worker takes it after the group in progress. Its `STOPPED_EARLY__…-r1.json` notice stays in `held/de/` as the record of the stop.

## 2026-12-03 Europe/Budapest - Claude (two false stops found; check fixes built; p5 updated from IHRA PDFs)

- **Live, found while searching:** group `de_flagged_pos21001-21500` held at 08:31 only by the client-file check (one reason said "criticism of Israel like any other country": a false alarm of the 5.1 check); group `de_flagged_pos22501-23000` stopped early at 10:59 (269 of 500) because six copies of one campaign post, differing only in links, got the same reason. 731 rows wait for a person. Nothing live was changed.
- **Fix built, not installed:** `runs/dev/check-fixes-20261203/` (record `CHANGES.md`): leaks are 25+ words copied from the instructions or a file path; copies differing only in links count as one post. 134/134 tests; dry run on both real cases passes.
- **p5 updated** from the official IHRA PDFs the owner saved in `spot_box/IHRA/`: the 11 examples confirmed word for word; Holocaust Denial written out from the IHRA definition of denial and distortion (relativization kept, as in the client's guide); Israel compared with the Nazis stays Anti-Israel. Now `p5-82e5a381fe5d`, 1,103 words; 128/130 tests (2 = untested gate).
- The request letter gained a fourth question: should trivialising comparisons ("climate Holocaust", yellow "unvaccinated" star) be Holocaust Denial, as the client's guide says, or not antisemitic in themselves, as IHRA's guidance says.

## 2026-12-03 Europe/Budapest - Claude (I1: request for the client's decisions, about 11:20)

- Draft for the owner to send, not sent: `spot_box/check/client/de_feedback-request_2026-12-03/` holds the letter (`..._request-for-your-decisions_2026-12-03.docx`) and the decision sheet (`..._your-decisions_2026-12-03.xlsx`): 261 rows of the first-500 file (165 + 35 + 24 disputes, 37 unsure; item 108 included), a yellow column for their final category, optional IHRA example and note, and a tab for other rows. Checked: every row matches the delivered file. Builders in `runs/dev/client-feedback-request-20261203/`.
- The letter also corrects the 2 December test figures for Anti-Israel rows (AI-made reference) and asks for the TEV survey statements.
- **Mistake:** a download loop wrote holocaustremembrance.com's 403 page over the owner's own `spot_box/IHRA/IHRA-non-legally-binding-working-definition-of-antisemitism-1.pdf`; no other copy existed. The error pages were removed; the owner downloads the IHRA PDFs in Safari (the site refuses automated downloads).

## 2026-12-03 Europe/Budapest - Claude (I2: new Judge instructions drafted in a copy)

- Draft `p5-4eff4f4794b3` in `runs/dev/judge-instructions-20261203/` (record: `CHANGES.md`, diff: `instructions-p4-to-p5.diff`). Live {spot} unchanged, still `p4-788a9ce0de66`.
- Adds the IHRA 11 examples with categories, "Zionism is racism" under example 7 (and the TEV survey statement), a target-and-stance check (a Nazi comparison counts only when aimed at Israel, Israelis, Zionists or Jews; item 108), hidden antisemitism through "Zionists"/"Israel", and keeps "reporting is not endorsement". The reason names the IHRA example. 353 → 918 words.
- IHRA wording: official copies refused automated reading; examples 5–11 checked word for word against Wikipedia's quotations of the official text, 1–4 against the client's guide.
- Tests in the copy: 128/130; the 2 failures are the untested-instructions gate (by design). With the gate satisfied in a throwaway copy: 130/130.
- Not tested on posts yet (I3). Installing it before I3 would hold every new group (`model_and_prompt_are_the_tested_ones`).

## 2026-12-03 Europe/Budapest - Claude (client feedback: improvement plan)

- The client reviewed disputed rows: {spot} is too lenient on Anti-Israel antisemitism, does not use the IHRA 11 examples (e.g. "Zionism is racism", TEV survey statement), and called item 108 (a condemnation of pro-Hamas marches) Anti-Israel. Reporting is handled correctly.
- Our records agree: of 8,396 rows the client flagged Anti-Israel we said Not Antisemitic on 4,423; that is 88% of all "they antisemitic, we not" disputes.
- Plan written: `docs/IMPROVEMENT_PLAN_2026-12-03_client-feedback.md` (proposal, nothing built). Cause: our instructions shortened the client's own guide (IHRA examples, "Israel as a racist project"); the AI-made answer key shares the leniency, so test figures for these rows overstate reliability.

## 2026-12-02 Europe/Budapest - Claude (client-format delivery installed, 15:31)

- Package 5.1 (per group) installed with the owner's yes: `checker/client.py`, `evidence.py`, `formats.py`; `export.py`, `config.py`, `appdata.py`, `sheets.py`, `__main__.py` changed. Built and tested in `runs/dev/client-delivery-20261202/` (record `INSTALL.md`); 130 tests pass live.
- 125 format files made from the original (19 s, 1.2 GB once). Worker restarted 15:31, judging again after 18 s, model not reloaded.
- 26 delivered groups written again from saved answers: all in `out/de/` with evidence, every check passed; separate scan of all 26 files: 12,600 rows, 0 empty added cells, 0 model names. The worker's file for the first 500 rows equals the hand-made client file except 2 quotes (trailing space kept).
- Old 27-column files: `spot_box/check/superseded/de/27-column-before-client-format-20261202/` (78 files, none deleted). Backup of code, documents and database: `runs/_archive/before-client-delivery-20261202/`.
- Mistake, no harm: the first re-issue run imported the separate copy's code and made an empty database in the copy's folder; nothing was written to live; the empty file was removed and the run repeated with the live code.
- The next three groups (16:23, 17:23, 18:32) arrived by themselves in the client format, every check passed: per-group delivery is done. Next: the combined job file and draft letter, or package 5.2.

## 2026-12-02 Europe/Budapest - Claude (production plan, about 14:10)

- Written on the owner's request: `docs/PRODUCTION_PLAN_2026-12-02.md` (proposal). Packages 5.1 (delivery in the client format by the worker), 5.2 (no waiting for a person) and 5.3 (memory and speed) come first; section 7 lists eight owner decisions.
- Nothing built or installed for it yet.

## 2026-12-02 Europe/Budapest - Claude (one slot and guard change, 12:53 and 13:20)

- 12:53, owner's yes: model server on one request slot (`OLLAMA_NUM_PARALLEL=1`), kept across restarts by the rewritten `script/ollama-serve-guard.sh` (restarts the Ollama app at most once per start of the Mac). It did not stop the surges.
- Cause found (strong evidence, not proof): the Ollama MLX runner's prefix cache of past requests (about 130 MB per row, no size setting) overshoots once after each model load and then settles; {spot}'s guard reloaded the model at the overshoot peak (swap growth 6 GB), restarting it 47 times overnight. Details: `runs/dev/swap-investigation-20261202/FINDINGS.md`.
- 13:20, owner's yes: guard swap-growth limit 6 GB to 16 GB (`checker/config.py`); worker restarted only, judging again after 15 s, model not reloaded. Backups: `runs/_archive/before-one-slot-20261202/`, `runs/_archive/before-guard-limit-20261202/`.
- Watching: `after_guard_change.py` summary at about 13:46; the memory recorder runs until about 01:00. Expected after tonight's 01:00 restart: one overshoot, no guard reload.

## 2026-12-02 Europe/Budapest - Claude (swap investigation, about 12:50)

- Findings and options: `runs/dev/swap-investigation-20261202/FINDINGS.md`. In short: the model server plans about 24 GiB of 32 (two request slots, {spot} needs one); surges to 29-31 GB every ~10 minutes from 01:00 to 11:31 wrote the 571 GB; the guard's 6 GB limit sits at the surge peak (47 reloads). Trigger of the surges not established.
- A recorder runs in a terminal tab until about 01:00 (`spot-memrecorder`, `samples-2.csv`). It only reads.
- Nothing on the live system was changed. Recommended first step, needs the owner's yes: one request slot (`OLLAMA_NUM_PARALLEL=1`).

## 2026-12-02 Europe/Budapest - Claude (client file: role names, no empty cells, about 12:45)

- Owner's rules: reports use the role names The Judge, The Cleaner, The Shortener, The Healer instead of exact model names; no empty cell anywhere; every delivery has an evidence file.
- Client folder `spot_box/check/client/de_first-500_2026-12-01/`: Excel rebuilt (`build_client_file_v2.py`, checked by `check_client_file_v2.py`: 0 problems), letter and evidence PDF updated to match. Earlier builds are in `spot_box/check/client/superseded/`. Nothing sent.
- Register of exact models: `docs/MODEL_VERSIONS.md` and `docs/model_versions.json` (the build refuses a model that is not in it).
- Judge Score = share of test cases in which the answer key agreed with that kind of verdict; Confidence Score = the same for the chosen category; both with their counts. They are not per-post probabilities. A real per-post figure would need a change to how The Judge is asked.
- **Not done:** the live checker still writes the 27-column report with the exact model name and ten empty columns. Making it write the client format for every group is the next step and needs the owner's yes.

## 2026-12-02 Europe/Budapest - Claude (first nightly restart, about 11:50)

- The 01:00 job worked: launchd started it, `shutdown` restarted as root, SPOT judged again 57 s after its last row, nothing lost. Evidence §16.
- **Open and serious: swap.** 571 GB written to swap between 01:00 and 11:50; the memory guard paused the worker 47 times; throughput held at about 475 rows an hour. Not seen the evening before with the same work. Cause unknown; nothing changed on the live system. Evidence §12, `docs/evidence/2026-12-01-nightly-restart/first-nightly-restart.txt`.
- **Decided:** every delivery to the client includes an evidence file. The first one (PDF) is made by `runs/dev/client-first500-20261201/build_evidence.py` and sits with the Excel file and letter; the letter mentions it. Making it automatic for every delivered group belongs in the production plan.
- Direction from the owner: deliver evidence, continuous delivery, no more test campaigns, training from time to time; production environment and workflow plan after the swap problem is fixed.
- Client file and letter: letter now signed as `{spot}` and dated 2 December 2026; recipient TEV confirmed by the owner (no placeholders left). Nothing sent.

## 2026-12-01 Europe/Budapest - Claude (client file and covering letter, about 18:15)

- On the owner's request, in `spot_box/check/client/de_first-500_2026-12-01/`: an Excel file and a covering letter (Word). **Nothing was sent.** The letter has highlighted fields to fill in.
- The 500 rows are the **first 500 with a category** (original sheet rows 10-1,434). Of the sheet's first 500 rows, 328 have no category and are not judged yet.
- File: the original sheet (tab, formatting, three columns) reduced to those rows, plus the 24 report columns, plus 8 columns (verdict, dispute type, quote, quote found, test support, test evidence, result id, judging time). Differs from the internal records on purpose: 12 quotes not found in their post are left empty; `SPOT Checked At` is the real judging time.
- Later: the owner confirmed these 500 rows. In the letter the recipient is filled as TEV (from project records, left highlighted for the owner to confirm); the sender fields are still open.
- Built and checked by `runs/dev/client-first500-20261201/` (`build_client_file.py`, `check_client_file.py`: 0 problems, `build_letter.py`). Not opened in Excel.
- Before promising the client anything about data handling: during development, command results in the AI coding session contained text of at least 25 stored posts, and the test reference was AI-labelled. The letter makes no data-handling promise.

## 2026-12-01 Europe/Budapest - Claude (restart observed, 17:53)

- The Mac restarted through **macOS Software Update** (17:52:44), not through the restart job's program, which never ran. macOS stayed 27.2; 27.2.1 is still listed.
- SPOT came back by itself: first row 45 s after the start, saved work intact, 9 of 9 health checks. Evidence §16.
- **Next:** after 01:00, run `.venv/bin/python -B checker/ops/check_after_restart.py` and read `/Library/Logs/spot-nightly-restart.log`; it should hold "nightly restart".

## 2026-12-01 Europe/Budapest - Claude (supervised restart test, prepared about 17:52)

- On the owner's instruction the restart command is waiting in a terminal for the owner's password. State before: `runs/checker/logs/before-restart-20261201.json`. macOS 27.2; update 27.2.1 was listed as available.
- **After the restart**, from the repository root: `.venv/bin/python -B checker/ops/check_after_restart.py`, then `.venv/bin/python -B runs/dev/report-layout-20261201/watch_next_report.py` (checks the first report the new code's worker writes). Compare with the saved state, record the result in evidence §16, and update `docs/DECISIONS_2026-12-01.md` and `README.md`.

## 2026-12-01 Europe/Budapest - Claude (nightly 01:00 restart)

- Installed 17:47 with the owner's password: `com.spot.nightly-restart`, program in `/Library/Application Support/spot/` (root-owned). Verified loaded, not yet run; installed files equal `checker/ops/`.
- **Next:** observe a real restart (supervised, or the first one at 01:00), then run `.venv/bin/python -B checker/ops/check_after_restart.py`. Check which program starts the model server.
- Remove: `sudo sh checker/ops/install-nightly-restart.sh --remove`. Evidence: `docs/EVIDENCE_2026-12-01.md` §16.
- Nothing committed.

## 2026-12-01 Europe/Budapest - Claude (report layout restored)

- On the owner's approval, installed the established report layout (sender's sheet plus the 24 old columns); SPOT details and check files now go to `box/details/`. Worker restarted gracefully at 17:21 (judging again after 21 s).
- Five delivered groups (2,100 rows) written again from saved answers; replaced-layout files moved to `box/superseded/de/`, none deleted.
- Backup of code, documents and database from before: `runs/_archive/before-report-layout-20261201/`.
- Undo: copy the four files `checker/{export.py,appdata.py,README.md,tests/test_checker.py}` back from that backup and restart the worker; it restores the replaced 14-column layout.
- Not done: PDF reports, nightly 1 AM restart, continuous learning, swap. Evidence: `docs/EVIDENCE_2026-12-01.md` §15.
- Nothing committed.

## 2026-12-01 Europe/Budapest - Claude (rebuild, 24/7, app refactor, documentation)

- Replaced the three-lane pipeline with `checker/` (one blind model call, comparison in code); released `p4-788a9ce0de66`.
- First 500 German flagged rows delivered; the remaining 32,081 queued in 65 batches; 24/7 on as `spot-checker`.
- Refactored the original app onto the checker (version 0.6.0). A simple substitute app made first was withdrawn.
- Old model services disabled; old app kept in `runs/_archive/` as `*.app-disabled` — opening 0.5.2 resumes the old run.
- Evidence: `docs/EVIDENCE_2026-12-01.md`. Decisions and open items: `docs/DECISIONS_2026-12-01.md`. Operation: `docs/CHECKER_RUNBOOK.md`.
- Later the same day, on the owner's decision: the 29,443 rows without a category were queued after the others (59 batches); safeguards and app adapted (evidence §13).
- Open: swap cause; commit and version; days-long and reboot tests; format of returned analysis; what an empty category means.
- Nothing committed.

## 2026-11-11 Europe/Budapest - Delivery (operator safeguards, measured route swap, model decision)

- Committed and merged the body of work that had been sitting uncommitted in the working tree: SSOT 0.4, failure policy and review routing, human case decisions and threat reports, automatic any-positive reporting, the native reports surface, the model-free contract regressions, CI, and documentation reconciliation. PR #84, merge commit `5da4f7c`, 23 reviewed commits.
- Swapped the governed classifier route to `ollama://gemma2:9b` with `ollama://qwen2.5:7b` as independent verifier, on 300-row same-sample evidence: binary recall 0.788 -> 0.936, binary F1 0.855 -> 0.918, six-way macro-F1 0.270 -> 0.354, +44% per-row latency.
- Re-ran the 30-row German acceptance under the new route: reference agreement 26.67% -> 40.00%, macro-F1 0.1755 -> 0.3201, zero analysis failures. Recorded in `docs/ACCEPTANCE_EVIDENCE_2026-11-11.md`. Formal acceptance remains held.
- Closed model selection in `docs/MODEL_SELECTION_DECISION_2026-11-11.md`: six-way autonomy is unsupported by every tested candidate (best 0.354; `Structural Antisemitism` 0.000 for all), the candidate ranking flips with the reference, and the binding constraint is label consistency rather than model scale. Binary triage is the reliable capability.
- Rejected the remaining size options on evidence: `qwen3.8:27b` produced 86% unparseable output at 8.5x latency; the Apertus family has only 8B and 70B, the 70B needs ~40 GB at INT4 against 32 GB of memory, and the 8B reproduces the documented malformed/ungrounded failure at 89.7%.
- **Disabled automatic AI reporting in the governed default.** The prior freeze covered one run's policy file only, so the next run would have resumed publishing branded reports from a 0.30-0.35 macro-F1 classifier. `ssot/ssot.json` now ships `enabled: false`, with activation gated on a decision record and an adjudicated gold set.
- Fixed two asymmetric-privilege defects: automatic-report PDF endpoints required only `view` (now `export_threat_report`, matching human-confirmed exports), and `DELETE /runs/{id}` purged the managed source workbook by default (now opt-in).
- Gave the append-only `events` table a reader (`GET /runs/{id}/events`), retired the dead `feedback_items` table behind a data-preserving guard, and unified the processed-row precedence ladder so the queue and run-record projections cannot disagree.
- Archived and purged the 62,024-row run so it could not be auto-recovered under a different route; its evidence (419 automatic AI reports plus policy, recheck, review history and logs) is preserved under `runs/_archive/2026-11-11-german-full-system-autoreports/`, and the managed source upload with all 62,024 canonical rows is retained.
- Verification: 116 model-free contract tests pass, preflight inference smoke passes for both classifier routes, Swift build and bundle install pass, and `/Applications/spot.app` is byte-identical to `main` for every runtime file. Documentation reconciled: all 41 registered routes documented, 116 machine-specific paths normalized, CHANGELOG brought to 0.5.1/0.5.2/current.
- Remaining gates: a human-confirmed gold set (the measured label inconsistency is the blocker, not the model), then a bounded pilot under the new route; full six-way autonomy and re-enabling automatic reporting both depend on that. Full-volume throughput and operator usability sign-off remain unestablished.

## 2026-11-08 Europe/Budapest - Codex (cockpit reports and human threat decisions)

- Added native Reports with per-run evaluation metrics, case totals, paginated cases and generated threat report history. Attached the existing German baseline and comparison evaluation summaries to their actual run records without altering original workbooks.
- Added explicit human confirmed-threat / false-alarm / unresolved decisions, closed-taxonomy human categories, actor/time, evidence-bound write tokens, decision history and evidence-change invalidation. Original model assignments remain intact.
- Added gated official `{spot}` PDF generation and current-report downloads with original post, saved human finding, model evidence, identities/times and hashes. Exact Unicode snapshots and export ledger records are retained locally. Stale decisions, false alarms, unresolved cases, operators and tampered reports cannot authorize current PDF downloads.
- Added the pinned reportlab runtime dependency and PDF regressions; visually inspected a multi-page synthetic report. Actual client rows were not confirmed or dismissed by the agent.
- Bounded learning exports now use an explicit human-corrected final label when present, while retaining the original model interpretation and existing conservative failure/fallback exclusions.

## 2026-11-08 Europe/Budapest - Codex (visible German acceptance evaluation)

- The project owner approved the German sample workbook and identified themselves as the designated acceptance reviewer.
- Added a reproducible balanced 30-row sample and scoring harness that keeps reference labels out of inference and never scores failed-analysis negative placeholders as successful predictions.
- Exercised watched intake in the installed cockpit and uncovered a missing `DEFAULT_PROGRESS_EVERY` import on the real production start path; fixed it and added a regression that executes the actual start builder.
- Exercised pause/resume/stop on the initial control run and started the full-review evaluation visibly in the cockpit.
- Replaced the obsolete native acceptance smoke's artificial run fixtures with attachment to a real run, explicit auth/permission checks, invalid-schema intake, and artifact download/hash checks.
- Baseline comparison exposed substantial drafter edits and malformed string metadata. Added source-preserving drafter validation and metadata shape handling, with regressions. Full suite: 70 tests passed before the comparison rerun.
- Final numerical evidence is in `docs/ACCEPTANCE_EVIDENCE_2026-11-08.md`: baseline 5/30 vs source-preserving 8/30 reference-label matches; operational smoke/hash checks and the synthetic none-mode failure review/sign-off gate passed. Engineering recommendation: hold acceptance pending reviewer adjudication.
- Corrected terminal-progress precedence, required complete canonical row coverage before sign-off, and preserved explicitly selected historical runs across native refresh. The final 71-test suite and native build passed.

## 2026-11-08 Europe/Budapest - Codex (local audit hardening)

- Added mandatory failure review, zero-confidence failure placeholders, and shared safety enforcement at canonical persistence/workbook boundaries.
- Added regressions for absent/invalid categories, total request failure, unstructured output, export eligibility, and inference smoke reporting.
- Corrected MLX response parsing and raised the bounded inference deadline to 120 seconds; added explicit primary/fallback smoke verification to preflight.
- Kept startup readiness separate from inference verification in the health response.
- Enabled native local authentication, generated non-default installation codes, and corrected session reuse when the actor changes.
- Blocked escalated/incomplete reviews from sign-off and excluded failed/escalated rows from learning export.
- Aligned active maintainer paths and shared model defaults; added one local regression entrypoint and a model-free GitHub workflow.
- Target-machine inference, native authentication, listener and deployment verification are recorded in `docs/AUDIT_EVIDENCE_2026-11-08.md`; fresh client acceptance is still required.

## 2026-05-20 Europe/Budapest - Codex ({spot} targeted code-comment audit cleanup)

- Objective: verify the active runtime inline comments against the current native-only and canonical-state contracts, then correct stale wording instead of assuming the documentation pass was sufficient.
- Changes:
  - corrected [`backend/services/run_state_service.py`](/Users/Shared/Projects/spot/backend/services/run_state_service.py) so the artifact label for `review_state.json` no longer describes it as browser-specific state
  - corrected the generated native config comments in [`app/macos/Sources/SpotCoreService.swift`](/Users/Shared/Projects/spot/app/macos/Sources/SpotCoreService.swift) so `SPOT_LOCAL_ACCESS_CODE` guidance is now conditional on auth actually being enabled for the runtime
  - refreshed [`docs/CODE_COMMENT_AUDIT.md`](/Users/Shared/Projects/spot/docs/CODE_COMMENT_AUDIT.md) to record the follow-up audit result
- Validation:
  - rescanned active code comments for the stale `browser` / `review_state.json` / native-auth wording that triggered the follow-up
  - `python3 -m py_compile backend/services/run_state_service.py src/trinity_spot_bundle.py` => passed

## 2026-05-20 Europe/Budapest - Codex ({spot} active documentation hardening pass)

- Objective: remove active documentation drift across the current `0.5.2` native-only baseline, including stale queue/native wording, missing runtime surfaces, and outdated planning references.
- Changes:
  - updated [`README.md`](/Users/Shared/Projects/spot/README.md) so the documentation map, active implementation summary, and backend endpoint inventory now reflect the current queue, recovery, intake, and native-runtime surface
  - expanded [`docs/ARCHITECTURE.md`](/Users/Shared/Projects/spot/docs/ARCHITECTURE.md) with the canonical persistence model, current indexed entities, and the current read/write split in runtime state resolution
  - rewrote [`docs/LOCAL_QUEUE_OPERATIONS_PLAN.md`](/Users/Shared/Projects/spot/docs/LOCAL_QUEUE_OPERATIONS_PLAN.md) around the current queue-backed appliance baseline instead of the earlier browser-dashboard transition framing
  - refreshed [`docs/FOUNDATION_HARDENING_PLAN.md`](/Users/Shared/Projects/spot/docs/FOUNDATION_HARDENING_PLAN.md) and [`docs/PROJECT_MANAGEMENT.md`](/Users/Shared/Projects/spot/docs/PROJECT_MANAGEMENT.md) so they point at the current remaining execution lane rather than pre-hardening next steps
  - marked [`docs/CODE_COMMENT_AUDIT.md`](/Users/Shared/Projects/spot/docs/CODE_COMMENT_AUDIT.md) and [`docs/NATIVE_APP_SCAFFOLD_SPEC.md`](/Users/Shared/Projects/spot/docs/NATIVE_APP_SCAFFOLD_SPEC.md) more clearly as point-in-time historical documents while aligning their top-level framing with the current `0.5.2` baseline
  - updated [`docs/NATIVE_APP_BUILD_HANDOFF.md`](/Users/Shared/Projects/spot/docs/NATIVE_APP_BUILD_HANDOFF.md) to reflect the hardened read-model behavior and explicit `review_state.json` persistence contract
- Validation:
  - rescanned active docs for stale `0.5.1`, browser-dashboard, and missing endpoint drift and confirmed the remaining `0.5.1` markers now exist only in explicitly historical notes
  - rescanned active docs for current queue/recovery/runtime surfaces including `run_rows`, `run_attempts`, `upload_rows`, `heal`, `delete`, recovery candidates, and native runtime suspend

## 2026-05-20 Europe/Budapest - Codex ({spot} issue #19 side-effect-free read-model delivery)

- Objective: move runtime read paths onto an observational resolver so GETs stop mutating canonical run state.
- Changes:
  - split [`backend/services/run_state_service.py`](/Users/Shared/Projects/spot/backend/services/run_state_service.py) into a non-mutating `resolve_run_record(...)` path and a mutating `refresh_run_record(...)` path that is now reserved for explicit write-oriented flows
  - switched read builders and recovery-candidate listing to consume the non-mutating resolver, including run detail, artifact center, review queue, row inspector, run listing, and recovery-candidate projection
  - switched GET read endpoints in [`backend/main.py`](/Users/Shared/Projects/spot/backend/main.py) onto the non-mutating resolver, including `/runs/{run_id}`, `/runs/{run_id}/state`, and `/classify/status/{run_id}`
  - updated [`src/trinity_spot_bundle.py`](/Users/Shared/Projects/spot/src/trinity_spot_bundle.py) to consume resolved run state without rewriting the run record as a side effect
  - extended [`backend/backend_contract_regression.py`](/Users/Shared/Projects/spot/backend/backend_contract_regression.py) to prove stale runs can be projected for reads without rewriting `run_record.json`, creating `review_state.json`, or bumping the indexed `runs` snapshot
- Validation:
  - `python3 -m py_compile backend/services/run_state_service.py backend/main.py backend/backend_contract_regression.py backend/ops_queue_regression.py src/trinity_spot_bundle.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed

## 2026-05-19 Europe/Budapest - Codex ({spot} issues #62 and #63 relation hardening delivery)

- Objective: finish the remaining relation-hardening slices by making segment claims atomic and by refusing to silently downgrade broken managed upload relations.
- Changes:
  - hardened [`backend/services/ops_db_service.py`](/Users/Shared/Projects/spot/backend/services/ops_db_service.py) so `claim_next_segment(...)` now claims work under a write lock with a conditional state guard and retry loop instead of a bare select-then-update sequence
  - added strict managed-upload resolution to `register_run(...)` and `update_run_snapshot(...)` so upload-backed runtime records fail explicitly when the referenced `uploads` row is missing instead of being downgraded to `None`
  - kept passive historical reads compatible by letting [`backend/services/run_state_service.py`](/Users/Shared/Projects/spot/backend/services/run_state_service.py) refresh legacy run records without forcing a managed-upload rewrite on every list/detail read
  - gated `/runs/{run_id}/retry`, `/recover`, and `/heal` in [`backend/main.py`](/Users/Shared/Projects/spot/backend/main.py) through the recovery-candidate audit so broken managed runs now return an explicit `409` with the integrity reason
  - extended [`backend/ops_queue_regression.py`](/Users/Shared/Projects/spot/backend/ops_queue_regression.py) with a competing-claim regression and updated [`backend/backend_contract_regression.py`](/Users/Shared/Projects/spot/backend/backend_contract_regression.py) to cover strict managed-upload enforcement plus the new API refusal behavior
- Validation:
  - `python3 -m py_compile backend/services/ops_db_service.py backend/services/run_state_service.py backend/main.py backend/ops_queue_regression.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-19 Europe/Budapest - Codex ({spot} issue #61 immutable run-row lineage delivery)

- Objective: deliver the first relation-hardening slice by making upload-backed canonical run rows carry explicit source-row lineage instead of relying on best-effort reconstruction.
- Changes:
  - rebuilt the `run_rows` schema in [`backend/services/ops_db_service.py`](/Users/Shared/Projects/spot/backend/services/ops_db_service.py) so upload-backed run rows now carry `source_row_index` and `source_row_hash` and keep a composite foreign-key relation on `(upload_id, sequence_index)` back to `upload_rows`
  - added automatic table-rebuild migration logic so older local DBs are promoted onto the stronger lineage-aware schema when missing the new relation shape
  - tightened `upsert_run_rows(...)` so upload-backed writes now fail explicitly when canonical upload lineage cannot be resolved for the target row
  - extended backend and queue regressions so upload-backed canonical rows prove persisted lineage and so missing lineage now fails as an explicit integrity error
- Validation:
  - `python3 -m py_compile backend/services/ops_db_service.py backend/backend_contract_regression.py backend/services/run_state_service.py src/pipeline.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed

## 2026-05-19 Europe/Budapest - Codex ({spot} relation hardening implementation plan and GitHub issue sync)

- Objective: turn the May 2026 relation audit into a concrete implementation plan, deliverable issues, and dependency-aware GitHub board order.
- Changes:
  - added [`docs/RELATION_HARDENING_IMPLEMENTATION_PLAN.md`](/Users/Shared/Projects/spot/docs/RELATION_HARDENING_IMPLEMENTATION_PLAN.md) with the scoped hardening phases, deliverable issue map, recommended delivery order, and explicit gate in front of the DB-first ingest lane
  - added the relation-hardening plan to the [`README.md`](/Users/Shared/Projects/spot/README.md) documentation map
  - created GitHub issues `#61` through `#63` for immutable row lineage, atomic segment claiming, and fail-fast managed relation handling
  - updated GitHub issues `#3`, `#17`, `#18`, `#22`, `#23`, `#24`, `#50`, and `#54` so their dependency sections and execution notes now reflect the audited delivery order
  - synced the new issues to GitHub Project `{spot} - From IDEA to LIVE`
- Validation:
  - `gh issue create` => created `#61`, `#62`, and `#63`
  - `gh issue edit` => updated `#3`, `#17`, `#18`, `#22`, `#23`, `#24`, `#50`, and `#54`
  - `gh project item-add 5 --owner moldovancsaba --url ...` => added `#61`, `#62`, and `#63` to the project board
  - `gh project item-list 5 --owner moldovancsaba --limit 250 --format json` => confirmed project sync

## 2026-05-19 Europe/Budapest - Codex ({spot} native recovery surface and shared model-root health-check documentation)

- Objective: document the now-implemented native recovery candidate surface and record the current health-check status for the shared model-root and unfinished-run relations.
- Changes:
  - expanded [`docs/LOCAL_APPLIANCE_RUNBOOK.md`](/Users/Shared/Projects/spot/docs/LOCAL_APPLIANCE_RUNBOOK.md) so the operator contract now includes unfinished-run recovery candidates, deletion semantics for inactive runs, and the native settings exposure of the shared model-root paths
  - recorded the recovery-action semantics explicitly: `resume` for attached paused workers, `recover` for upload-backed queued segment recovery, `retry` for non-upload restarts, and `broken` for runs missing required restart state
  - confirmed the shared model-root contract is now wired end to end across bootstrap, preflight, bundled launch, and the native SwiftUI settings surface
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py backend/backend_contract_regression.py backend/ops_queue_regression.py backend/segment_worker.py src/benchmark.py src/targeted_adjudication_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed
  - `.venv/bin/python src/targeted_adjudication_regression.py` => passed
  - `python3 -m src.cli bootstrap --project-root . --venv-path .venv --requirements requirements.txt --ssot ssot/ssot.json --runs-dir runs --logs-dir logs --skip-install` => passed
  - `.venv/bin/python -m src.cli preflight --ssot ssot/ssot.json --runs-dir runs --port 8765` => passed with `errors=0`, `warnings=0`
  - `cd app/macos && swift package dump-package >/dev/null && swift build && bash -n ./build-icon.sh && bash -n ./build-bundle.sh && bash -n ./install-bundle.sh && plutil -lint ./Info.plist` => passed

## 2026-05-18 Europe/Budapest - Codex ({spot} shared model root standardization and machine-install documentation)

- Objective: standardize `{spot}` model storage under `/Users/Shared/Models/spot`, migrate the current machine onto that layout, and document the install pattern for future Apple Silicon machines.
- Changes:
  - added explicit shared model-root defaults and native launch wiring so `{spot}` now targets `/Users/Shared/Models/spot/huggingface` and `/Users/Shared/Models/spot/ollama`
  - migrated the active MLX/Hugging Face cache and Ollama store into the new `{spot}` shared roots
  - pulled the missing Ollama fallback tag `llama3.2:1b` into the shared `{spot}` store
  - replaced the legacy per-user Hugging Face cache path `~/.cache/huggingface` with a symlink to `/Users/Shared/Models/spot/huggingface`
  - expanded [`docs/LOCAL_APPLIANCE_RUNBOOK.md`](/Users/Shared/Projects/spot/docs/LOCAL_APPLIANCE_RUNBOOK.md) and [`READMEDEV.md`](/Users/Shared/Projects/spot/READMEDEV.md) so future machine installs have a concrete shared-model provisioning checklist
- Validation:
  - `python3 -m py_compile src/defaults.py src/bootstrap.py src/preflight.py src/classifier.py src/cli.py backend/main.py` => passed
  - `bash -n app/macos/build-bundle.sh` => passed
  - `cd app/macos && swift build` => passed
  - `.venv/bin/python -m src.cli bootstrap --project-root . --venv-path .venv --requirements requirements.txt --ssot ssot/ssot.json --runs-dir runs --logs-dir logs --skip-install` => passed
  - `.venv/bin/python -m src.cli preflight --ssot ssot/ssot.json --runs-dir runs --port 8765` => passed with `errors=0`, `warnings=0`

## 2026-05-13 Europe/Budapest - Codex ({spot} DB-first ingest and bounded self-learning planning lane)

- Objective: turn the repo discussion about canonical-schema-first ingest, DB-backed runtime truth, and bounded model improvement into an executable `{spot}` implementation lane.
- Changes:
  - added [`docs/DB_FIRST_SELF_LEARNING_EXECUTION_PLAN.md`](/Users/Shared/Projects/spot/docs/DB_FIRST_SELF_LEARNING_EXECUTION_PLAN.md) with the target architecture, guardrails, delivery phases, and recommended local training stack
  - created milestone `{spot} v0.6.0 DB-First Ingest & Learning Loop`
  - created GitHub epic `#50` plus concrete delivery issues `#51` through `#60` covering canonical intake schema, importer/exporter adapters, DB-first classification, governed feedback capture, offline evaluation, Apple Silicon fine-tuning, candidate registry, and active learning
  - added the new issues to GitHub Project `{spot} - From IDEA to LIVE` and placed them in dependency-aware status lanes behind the active canonical-state hardening work
- Validation:
  - `gh issue list --limit 100` => confirmed new issues `#50` through `#60`
  - `gh project item-list 5 --owner moldovancsaba --limit 100 --format json` => confirmed new board items and statuses

## 2026-05-13 Europe/Budapest - Codex ({spot} Apple-Silicon-only learning lane correction)

- Objective: remove accidental secondary-framework framing from the new planning lane and make the training/runtime roadmap explicitly Apple-Silicon-only.
- Changes:
  - updated [`docs/DB_FIRST_SELF_LEARNING_EXECUTION_PLAN.md`](/Users/Shared/Projects/spot/docs/DB_FIRST_SELF_LEARNING_EXECUTION_PLAN.md) so the active `{spot}` learning plan uses `mlx-lm` only and excludes `Axolotl`, `LLaMA-Factory`, and `Unsloth` from the delivery lane
  - updated GitHub issues `#50` and `#58` so the public implementation plan now states that the active training path is Apple Silicon only
- Validation:
  - `gh issue view 50`
  - `gh issue view 58`

## 2026-05-13 Europe/Budapest - Codex ({spot} canonical intake schema first implementation slice)

- Objective: start issue `#51` by making the intake contract explicit in code and by persisting source-row provenance in the DB-backed upload layer.
- Changes:
  - added canonical intake schema definitions to [`src/models.py`](/Users/Shared/Projects/spot/src/models.py) with schema version `spot.input-row.v1alpha1`
  - changed [`src/excel_io.py`](/Users/Shared/Projects/spot/src/excel_io.py) so workbook intake rows are canonicalized into a structured row shape before manifest/storage projection
  - extended `upload_rows` in [`backend/services/ops_db_service.py`](/Users/Shared/Projects/spot/backend/services/ops_db_service.py) with schema version, normalization status, and source provenance fields
  - changed [`backend/services/excel_service.py`](/Users/Shared/Projects/spot/backend/services/excel_service.py) to persist the canonical schema version in upload validation metadata and to write canonicalized intake rows into the DB
  - rewrote [`docs/INGESTION.md`](/Users/Shared/Projects/spot/docs/INGESTION.md) around the canonical-row contract instead of only the workbook header order
- Validation:
  - `python3 -m py_compile src/models.py src/excel_io.py backend/services/excel_service.py backend/services/ops_db_service.py` => passed

## 2026-05-13 Europe/Budapest - Codex ({spot} canonical intake validation summary and importer scaffold)

- Objective: continue issues `#51` and `#52` by formalizing canonical intake validation summaries and introducing the first source-adapter abstraction for the existing workbook path.
- Changes:
  - added `summarize_canonical_input_rows(...)` in [`src/excel_io.py`](/Users/Shared/Projects/spot/src/excel_io.py) so accepted-row, quarantine, rejection, schema-version, and source-type semantics are explicit in code
  - changed [`backend/services/excel_service.py`](/Users/Shared/Projects/spot/backend/services/excel_service.py) so upload validation metadata now carries canonical validation summary fields instead of only workbook-specific counters
  - added [`src/intake_adapters.py`](/Users/Shared/Projects/spot/src/intake_adapters.py) with the first importer abstraction and `.xlsx` implementation, so the current workbook path now flows through a source-adapter seam
  - extended [`backend/backend_contract_regression.py`](/Users/Shared/Projects/spot/backend/backend_contract_regression.py) to assert schema version, normalization status, provenance, and canonical validation summary fields for both fresh intake and legacy materialization
- Validation:
  - `python3 -m py_compile src/intake_adapters.py src/models.py src/excel_io.py backend/services/excel_service.py backend/services/ops_db_service.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_intake_writes_row_manifest_for_accepted_upload backend.backend_contract_regression.BackendContractRegressionTests.test_ensure_upload_rows_materialized_backfills_legacy_upload` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} 0.5.2 bounded export docs promotion)

- Objective: promote the active workspace baseline after the bounded `{trinity}` / `{train}` Spot export seam landed, and align maintainer-facing install/update docs to that new current state.
- Changes:
  - promoted the active workspace baseline from `0.5.1` to `0.5.2` and the pipeline marker from `mvp-0.5.1` to `mvp-0.5.2`
  - updated backend runtime version reporting and native bundle metadata to the `0.5.2` baseline
  - updated `README.md`, `READMEDEV.md`, `README_BRIEF.md`, `docs/CLIENT_PACKAGE.md`, and `docs/LOCAL_APPLIANCE_RUNBOOK.md` so the supported install/update path and the bounded `{trinity}` / `{train}` export command are documented together
  - kept the acceptance wording explicit: the bounded export seam is working and locally validated, but fresh client-machine acceptance evidence is still a separate gate
- Files touched:
  - `VERSION`
  - `src/__init__.py`
  - `backend/main.py`
  - `app/macos/Info.plist`
  - `README.md`
  - `READMEDEV.md`
  - `README_BRIEF.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/ARCHITECTURE.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py backend/backend_contract_regression.py backend/ops_queue_regression.py backend/segment_worker.py src/benchmark.py src/targeted_adjudication_regression.py src/trinity_spot_bundle.py src/trinity_spot_bundle_regression.py` => passed
  - `PYTHONPATH=/Users/Shared/Projects/spot .venv/bin/python backend/backend_contract_regression.py` => passed
  - `PYTHONPATH=/Users/Shared/Projects/spot .venv/bin/python backend/ops_queue_regression.py` => passed
  - `cd app/macos && swift package dump-package >/dev/null && swift build && bash -n ./build-icon.sh && bash -n ./build-bundle.sh && bash -n ./install-bundle.sh && plutil -lint ./Info.plist` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} bounded Trinity/Train bundle export)

- Objective: add the first explicit `{spot}` export seam that lets reviewed run rows feed the bounded `{trinity}` / `{train}` Spot review-policy loop without inventing broader live-runtime integration.
- Changes:
  - added `src/trinity_spot_bundle.py` with a bounded `trinity.spot.v1alpha1` export path that converts reviewed canonical Spot rows into `spot-review-policy-learning` bundle files
  - added `python -m src.cli export-trinity-spot-bundles --run-id ... --company-id ... --output-dir ...` so maintainers can export reviewed rows directly from local run artefacts
  - limited export eligibility to reviewed/escalated rows with saved `confirm` or `adjust` decisions and documented the new command in `README.md` and `AGENTS.md`
  - added `src/trinity_spot_bundle_regression.py` and validated one generated export against `{train}`'s `load_trinity_spot_training_bundle(...)` loader
- Files touched:
  - `src/trinity_spot_bundle.py`
  - `src/cli.py`
  - `src/trinity_spot_bundle_regression.py`
  - `README.md`
  - `AGENTS.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py backend/backend_contract_regression.py backend/ops_queue_regression.py backend/segment_worker.py src/benchmark.py src/targeted_adjudication_regression.py src/trinity_spot_bundle.py src/trinity_spot_bundle_regression.py` => passed
  - `PYTHONPATH=/Users/Shared/Projects/spot .venv/bin/python src/trinity_spot_bundle_regression.py` => passed
  - generated a real bundle with `{spot}` and loaded it via `{train}` using `PYTHONPATH=core uv run python -c 'from train_core.trinity_trace_loader import load_trinity_spot_training_bundle ...'` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} P0 Run Presentation Canonicalization)

- Objective: finish the current `#19` cleanup pass by making run-list, run-state, detail, and artifact-center presentation fields inherit canonicalized progress and review summaries instead of raw `progress.json` counters.
- Changes:
  - added resolved row-counter helpers to `run_state_service` so run presentation fields now use canonical `run_rows` first, segment summaries second, and stale file counters last
  - changed `refresh_run_record(...)` to rewrite presented `progress`, `processing_stats`, top-level progress counters, and review summary from the canonical projection layer
  - kept raw lifecycle metadata such as `started_at`, `completed_at`, and messages from `progress.json`, while replacing only the drift-prone numeric counters
  - added regression coverage proving `/runs/{run_id}` no longer trusts stale `progress.json` row counts over committed canonical row state
- Files touched:
  - `backend/services/run_state_service.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/services/run_state_service.py backend/backend_contract_regression.py backend/main.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_run_read_surface_prefers_canonical_progress_over_stale_progress_file` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} P0 Canonical Progress Precedence Cleanup)

- Objective: continue `#19` by normalizing run/upload summary precedence so queue and dashboard surfaces stop trusting file-derived progress counters over canonical DB state.
- Changes:
  - added centralized helpers in `ops_db_service` for resolving total rows, processed rows, and processing stats
  - changed resolved run snapshots to derive row counters from canonical `run_rows` first, segment counters second, and indexed run snapshot data last
  - stopped using `progress.json` as a higher-priority source for processed row counts in queue and dashboard summaries
  - changed upload queue summaries to derive row progress and processing stats from the same canonical precedence contract used by resolved run snapshots
  - added regression coverage proving stale `progress.json` row counts do not outrank canonical committed row state
- Files touched:
  - `backend/services/ops_db_service.py`
  - `backend/ops_queue_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/services/ops_db_service.py backend/ops_queue_regression.py` => passed
  - `.venv/bin/python -m unittest backend.ops_queue_regression.OpsQueueRegressionTests.test_upload_queue_summary_does_not_trust_stale_progress_rows_over_canonical_state` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} P0 Read-Path Side-Effect Purification)

- Objective: start `#19` by removing hidden checkpoint/output repair work from normal review and detail reads while preserving explicit migration/sync paths for legacy runs.
- Changes:
  - changed canonical review-state projection so projecting from `run_rows` no longer writes `review_state.json` as a side effect
  - restricted `review_state.json` persistence to explicit sync and review-write paths instead of GET-driven read paths
  - changed `refresh_run_record`, `build_run_detail`, `build_review_queue`, and `build_row_inspector` to use pure canonical projections without automatic checkpoint backfill
  - preserved the explicit compatibility bridge in `sync_review_rows_from_output(...)` and the explicit `POST /runs/{run_id}/migrate-row-state` endpoint for legacy/output-backed runs
  - fixed the review-row POST path so, after an explicit migration, it reprojects review state instead of rereading a stale persisted file
  - updated backend regressions to prove review reads no longer import live checkpoint rows unless an explicit sync is invoked
- Files touched:
  - `backend/main.py`
  - `backend/services/run_state_service.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/services/run_state_service.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_signoff_requires_review_completion backend.backend_contract_regression.BackendContractRegressionTests.test_review_queue_does_not_import_live_checkpoint_rows_without_explicit_sync` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-11 Europe/Budapest - Codex ({spot} P0 Canonical Final Merge Recovery)

- Objective: reduce another remaining child-run filesystem dependency in `#18` by making final run assembly recover missing segment outputs from committed canonical state.
- Changes:
  - added worker helper logic to rebuild a segment workbook from canonical `run_rows` even when the child-run `input.xlsx` and `output.xlsx` are both missing locally
  - changed final run merge to iterate canonical segment records from the ops DB instead of only merging whatever segment directories already contain `output.xlsx`
  - added recovery behavior so a `COMPLETED` segment with full committed progress can recreate its missing output workbook before aggregate merge
  - added queue regression coverage proving a completed segment can restore its missing segment workbook from canonical state alone
- Files touched:
  - `backend/segment_worker.py`
  - `backend/services/ops_db_service.py`
  - `backend/ops_queue_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/segment_worker.py backend/services/ops_db_service.py backend/ops_queue_regression.py` => passed
  - `.venv/bin/python -m unittest backend.ops_queue_regression.OpsQueueRegressionTests.test_rebuild_segment_output_from_canonical_restores_missing_completed_segment_output` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex (Versioning And Documentation Audit)

- Objective: promote the active workspace baseline and audit the maintainer-facing documentation for version drift, source-distribution ambiguity, and incomplete install/update guidance.
- Changes:
  - promoted active workspace markers from `0.5.0` to `0.5.1` and the pipeline marker from `mvp-0.5.0` to `mvp-0.5.1`
  - updated backend runtime version reporting and native bundle metadata to the `0.5.1` baseline
  - rewrote active README sections so the repo no longer reads like an open-source/public-installer distribution when no license or package channel exists
  - clarified the supported source-checkout install, update, removal, and maintenance path for the native local appliance
  - aligned the client package, developer handover, local appliance runbook, and active baseline docs to the same maintainer/support posture
- Files touched:
  - `VERSION`
  - `src/__init__.py`
  - `backend/main.py`
  - `app/macos/Info.plist`
  - `app/macos/README.md`
  - `README.md`
  - `READMEDEV.md`
  - `README_BRIEF.md`
  - `docs/ARCHITECTURE.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/LOCAL_QUEUE_OPERATIONS_PLAN.md`
  - `docs/NATIVE_APP_SCAFFOLD_SPEC.md`
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/CODE_COMMENT_AUDIT.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py src/__init__.py` => passed
  - `plutil -lint app/macos/Info.plist` => passed

## 2026-05-10 Europe/Budapest - Codex (Industry Feature Research And GitHub Ideabank Refresh)

- Objective: research current leader platforms adjacent to `{spot}`, convert the strongest recurring capabilities into an auditable ideabank source, and use that to normalize GitHub planning quality.
- Changes:
  - added an official-source research note covering trust and safety, moderation, consumer-intelligence, and review/compliance platforms relevant to `{spot}`
  - distilled recurring market patterns into a `{spot}`-specific top-25 feature candidate list
  - used that feature list as the source basis for GitHub ideabank issue creation and project-board cleanup
- Files touched:
  - `docs/INDUSTRY_FEATURE_RESEARCH_2026-05-10.md`
  - `docs/HANDOVER.md`

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Canonical Read-Path Hardening)

- Objective: push `#17` further by removing normal review/detail reads from the `output.xlsx` truth path while keeping explicit migration available for legacy runs.
- Changes:
  - changed canonical review-state projection so normal review/detail reads use `run_rows` and only checkpoint import remains as a temporary in-flight compatibility bridge
  - stopped `build_run_detail`, `build_review_queue`, and `build_row_inspector` from opportunistically parsing `output.xlsx` during reads
  - kept explicit legacy workbook import behind `POST /runs/{run_id}/migrate-row-state`
  - changed review-row mutation so an explicit reviewer action can still promote a legacy output-backed row into canonical state before saving the review decision
  - added regression coverage proving read paths no longer parse `output.xlsx` unless migration is invoked explicitly
- Files touched:
  - `backend/main.py`
  - `backend/services/run_state_service.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/services/run_state_service.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Segment Progress From Row Commits)

- Objective: start `#18` by moving segment `processed_rows` updates into the child row-commit path so the parent worker stops inferring segment progress from row-range scans and checkpoint polling.
- Changes:
  - extended `src.cli classify` and `src.pipeline.run_classification(...)` with `canonical_segment_id`
  - changed row completion in `src/pipeline.py` so canonical row persistence and segment-progress updates now happen from the same commit path
  - changed checkpoint resume initialization so resumed committed rows immediately restore segment `processed_rows`
  - changed `backend/segment_worker.py` to pass the owning `segment_id` into the child classifier and to read committed segment counters from `build_run_segment_summary(...)` instead of recomputing per-segment progress from canonical row-range scans
  - added regression coverage proving classification now advances segment progress directly from row commits
- Files touched:
  - `src/cli.py`
  - `src/pipeline.py`
  - `backend/segment_worker.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/cli.py src/pipeline.py backend/segment_worker.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_run_classification_advances_segment_progress_from_row_commits` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Segment-Counter-First Worker Accounting)

- Objective: continue `#18` by removing more parent-side processed-row inference so startup, live progress, completion, suspend, cancel, and failure paths all prefer committed segment counters over canonical row-range scans.
- Changes:
  - added a shared runtime-stats helper in `backend/segment_worker.py` that combines committed segment totals with canonical threat/review/judge counters
  - changed segment-worker startup accounting to derive `processed_rows` from `build_run_segment_summary(...)`
  - changed resumed-segment bootstrapping to use the claimed segment record's committed `processed_rows` instead of recomputing row-range summaries
  - changed in-loop, post-segment, suspend, cancel, and failure progress writes to reuse the same segment-counter-first runtime stats
- Files touched:
  - `backend/segment_worker.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/segment_worker.py src/cli.py src/pipeline.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Canonical-First Child Resume)

- Objective: continue `#18` by making resumed child classification trust committed canonical `run_rows` before checkpoint replay when deciding which rows are already done.
- Changes:
  - added canonical committed-result restoration in `src/pipeline.py` for resumed classification runs
  - changed resume initialization so checkpoint replay only fills rows still missing from canonical state
  - added regression coverage proving a resumed classification run can skip already committed rows even when `result_checkpoint.jsonl` is absent
- Files touched:
  - `src/pipeline.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/pipeline.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_run_classification_resumes_from_canonical_rows_without_checkpoint` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Resume Heuristic From Committed Segment State)

- Objective: continue `#18` by removing the segment-worker resume heuristic that depended on `result_checkpoint.jsonl` existence and replacing it with a committed-segment-progress rule.
- Changes:
  - added an explicit `_should_resume_segment_attempt(...)` helper in `backend/segment_worker.py`
  - changed segment resume gating so the worker resumes when `resume_existing` is requested and the claimed segment already has committed `processed_rows > 0`
  - changed resume logging so the worker distinguishes `committed state` from `committed state + checkpoint`
  - added queue regression coverage proving resume gating now uses committed segment progress rather than checkpoint-file presence
- Files touched:
  - `backend/segment_worker.py`
  - `backend/ops_queue_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/segment_worker.py backend/ops_queue_regression.py` => passed
  - `.venv/bin/python -m unittest backend.ops_queue_regression.OpsQueueRegressionTests.test_resume_segment_attempt_uses_committed_progress_not_checkpoint_presence` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Canonical Segment Output Rebuild On Child Failure)

- Objective: continue `#18` by removing one more child-run filesystem dependency from segment completion: when a child classify process dies after fully committing its rows, rebuild the segment workbook from canonical `run_rows` instead of failing solely because the child output file is missing.
- Changes:
  - added `rebuild_output_from_canonical(...)` in `src/pipeline.py` to reconstruct a governed output workbook from canonical committed rows
  - changed `backend/segment_worker.py` so a non-zero child exit can recover by rebuilding the segment output from canonical state when the committed row count already covers the full segment
  - added regression coverage proving canonical output rebuild works and remains compatible with review queue projection
- Files touched:
  - `src/pipeline.py`
  - `backend/segment_worker.py`
  - `backend/backend_contract_regression.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/pipeline.py backend/segment_worker.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python -m unittest backend.backend_contract_regression.BackendContractRegressionTests.test_rebuild_output_from_canonical_recreates_segment_output` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/ops_queue_regression.py` => passed

## 2026-05-10 Europe/Budapest - Codex ({spot} P0 Canonical Run-Row Migration Start)

- Objective: start `#17` by making canonical `run_rows` backfill explicit for legacy and interrupted runs while preserving read-path backfill as a temporary compatibility bridge.
- Changes:
  - added backend `POST /runs/{run_id}/migrate-row-state` as a manage-run endpoint for explicit canonical row-state migration
  - changed run-row checkpoint import so checkpoint replay can backfill all completed rows into `run_rows`, not only `REVIEW_REQUIRED` rows
  - preserved output-workbook and read-path backfill as deterministic compatibility paths for completed legacy runs while projecting review state from canonical `run_rows`
  - added backend regression coverage for output-backed migration and checkpoint-backed non-review row migration
- Files touched:
  - `backend/main.py`
  - `backend/services/run_state_service.py`
  - `backend/backend_contract_regression.py`
  - `README.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/services/run_state_service.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed

## 2026-05-07 Europe/Budapest - Codex (Repository Structure And Documentation Normalization)

- Objective: normalize the active repository layout and maintainer-facing documentation around the current `0.5.0` baseline.
- Changes:
  - renamed the native app source root from `app/spot-app` to `app/macos`
  - aligned version markers to `0.5.0` across the active workspace surfaces
  - documented that `app/macos/.build/` and `app/macos/dist/` are generated, disposable, and intentionally untracked
  - refreshed active maintainer docs so the current baseline describes the native supervisor layer explicitly without rewriting historical delivery records
- Files touched:
  - `.gitignore`
  - `VERSION`
  - `src/__init__.py`
  - `backend/main.py`
  - `README.md`
  - `READMEDEV.md`
  - `README_BRIEF.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/PROJECT_MANAGEMENT.md`
  - `docs/BROWSER_OPERATOR_CONTRACT.md`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/NATIVE_APP_SCAFFOLD_SPEC.md`
  - `app/macos/README.md`
  - `app/macos/install-bundle.sh`
- Historical note:
  - older entries below still reference `app/spot-app` because they describe the repo state at the time they were written
  - do not rewrite those entries as if the historical path never existed

## 2026-05-06 Europe/Budapest - Codex (Native Supervisor Lifecycle And Resume Contract)

- Objective: make `spot.app` behave like a supervised local appliance instead of a native shell with a loosely managed backend.
- Changes:
  - added backend `POST /native/runtime/suspend` so the native supervisor can request resumable shutdown for active runs without converting them into operator cancellations
  - changed `backend/segment_worker.py` so supervisor shutdown now writes `INTERRUPTED`, reconciles in-flight segments back to `QUEUED`, and preserves recoverability on the next launch
  - kept operator `cancel` as a separate path that still writes `CANCELLED`
  - changed `SpotCoreService` so native stop, restart, and app termination all suspend active runs before stopping the runtime
  - added native startup auto-recovery for interrupted resumable runs
  - changed `script/build_and_run.sh` so the dev wrapper no longer starts the backend outside `spot.app`
  - added backend regression coverage for the new suspend contract
- Files touched:
  - `backend/main.py`
  - `backend/segment_worker.py`
  - `backend/backend_contract_regression.py`
  - `app/spot-app/Sources/SpotApp.swift`
  - `app/spot-app/Sources/SpotCoreService.swift`
  - `app/spot-app/Sources/SpotModels.swift`
  - `script/build_and_run.sh`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/services/run_state_service.py backend/segment_worker.py backend/backend_contract_regression.py` => passed
  - `.venv/bin/python backend/backend_contract_regression.py` => passed
  - `cd app/spot-app && swift build` => passed
  - `bash -n script/build_and_run.sh && bash -n app/spot-app/build-bundle.sh` => passed

## 2026-05-05 Europe/Budapest - Codex (Native Dashboard And Summary Recovery Fixes)

- Objective: fix the native dashboard path where watched-folder intake could succeed locally while mission control still showed stale or empty run state.
- Changes:
  - hardened native `SpotRunProgress` decoding so local `run_record.json` files with ISO timestamp strings no longer fail to decode in the Swift shell
  - changed native fallback selection to prefer real local run records over stale inbox-history `run_started` events
  - changed native upload fallback to read local `upload.json` files when `/uploads` is unavailable or late
  - changed backend summary refresh so `/runs`, `/runs/{run_id}`, `/runs/{run_id}/state`, and artifact-center summaries no longer rescan `output.xlsx` on every refresh
  - preserved workbook review synchronization on review-specific routes only
  - updated native handoff docs to describe watched-folder intake, inbox activity persistence, local file fallback, and lightweight summary routing
- Files touched:
  - `app/spot-app/Sources/SpotModels.swift`
  - `app/spot-app/Sources/SpotCoreService.swift`
  - `app/spot-app/Sources/SpotViews/SpotWorkspaceView.swift`
  - `backend/main.py`
  - `backend/services/run_state_service.py`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/services/run_state_service.py` => passed
  - native backend probe after restart: `/api/health`, `/runs`, `/uploads`, `/operations/overview`, and `/runs/minta-ne-metorsza-g-20260505-204351/detail` all responded quickly
  - `swift build` => passed
  - `bash app/spot-app/build-bundle.sh` => passed

## 2026-03-18 Europe/Budapest - Codex (Pre-Delivery Truth Correction)

- Objective: restore one clear current-state picture before first client delivery by aligning version markers, SSOT-facing docs, and acceptance documentation boundaries.
- Changes:
  - corrected the canonical workspace version marker by updating `VERSION` to `0.4.0`
  - turned `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md` back into a reusable current-baseline template
  - preserved the old filled `0.3.2` acceptance session as `docs/ACCEPTANCE_EVIDENCE_2026-03-18.md`
  - restored `docs/BENCHMARK_CHECKLIST.md` and `docs/UAT_CHECKLIST.md` as current `0.4.0` operational checklists instead of historical session records
  - updated README, developer handover, architecture, production, and project-management docs to state the real implementation stage: core runtime and browser operator workflow implemented, live current-baseline acceptance still pending
  - updated SSOT wording so the local browser operator surface is explicitly treated as an operational layer and not a second source of product truth
  - clarified that `backend/browser_operator_smoke.py` is deterministic browser integration smoke and not a substitute for live client acceptance
- Files touched:
  - `VERSION`
  - `CHANGELOG.md`
  - `README.md`
  - `READMEDEV.md`
  - `README_BRIEF.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/ACCEPTANCE_EVIDENCE_2026-03-18.md`
  - `docs/ARCHITECTURE.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/PROJECT_MANAGEMENT.md`
  - `docs/BROWSER_PRODUCTIONIZATION_CONTRACT.md`
  - `docs/BROWSER_PRODUCTIONIZATION_EXECUTION_PLAN.md`
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/PRODUCTION_PLAN.md`
  - `ssot/SSOT.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py backend/browser_operator_smoke.py` => passed
  - `python3 -m src.cli bootstrap --project-root . --venv-path .venv --requirements requirements.txt --ssot ssot/ssot.json --runs-dir runs --logs-dir logs --skip-install` => passed
  - `SPOT_PRODUCTION_MODE=1 .venv/bin/python -m src.cli preflight --ssot ssot/ssot.json --runs-dir runs --port 8765` => passed
  - `.venv/bin/python backend/browser_operator_smoke.py` => passed with `session_role=admin`, accepted upload intake, synthetic completed run, sign-off `accepted_with_conditions`, `retry_status=409`, and browser page render checks
  - `bash -n start_browser_appliance.sh` => passed

## 2026-03-18 Europe/Budapest - Codex (Version And Documentation Normalization)

- Objective: remove drift between the implemented browser-enabled workspace, active docs, and historical release records.
- Changes:
  - promoted the active workspace baseline to `0.4.0`
  - promoted the active pipeline baseline to `mvp-0.4.0`
  - aligned active current-state docs to the `0.4.0` workspace baseline
  - relabeled acceptance benchmark/UAT documents as `0.3.2` acceptance-session evidence rather than current workspace baseline docs
  - corrected the historical `v0.3.1` release documents so they no longer claim the later Granite drafter route
- Files touched:
  - `src/__init__.py`
  - `backend/main.py`
  - `README.md`
  - `README_BRIEF.md`
  - `docs/ARCHITECTURE.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/RELEASE_NOTES_0.3.1.md`
  - `docs/GITHUB_RELEASE_v0.3.1.md`
  - `docs/HANDOVER.md`
- Validation:
  - active runtime version markers now resolve to workspace `0.4.0` and pipeline `mvp-0.4.0`
  - historical `v0.3.1` docs remain explicitly shipped-release records
- Known follow-up:
  - carry the `0.4.0` baseline consistently into future browser-phase release notes once that milestone is ready to ship

## 2026-03-18 Europe/Budapest - Codex (Browser Recovery Flows)

- Objective: implement operator-safe retry, cancel, and recovery flows for the browser run lifecycle.
- Changes:
  - added role-gated run management permission for local operator/admin sessions
  - persisted `start_payload` in run records so browser retries can restart a failed or cancelled run deterministically
  - added `POST /runs/{run_id}/cancel`, `POST /runs/{run_id}/retry`, and `POST /runs/{run_id}/recover`
  - exposed pause/resume/cancel/retry/recover controls on the dedicated run-detail browser page
  - extended shaped run detail with `available_operations` and `recovery` status
  - aligned README and browser operator contract docs to the new run-operations surface
- Files touched:
  - `backend/services/auth_service.py`
  - `backend/services/run_state_service.py`
  - `backend/main.py`
  - `README.md`
  - `docs/BROWSER_OPERATOR_CONTRACT.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py` => passed
  - `.venv/bin/python` TestClient smoke => passed for run detail recovery contract, `recover`, `retry`, and `cancel` on a synthetic failed run record
- Known follow-up:
  - add browser-surface handling for rejected upload revalidation and richer failure messaging if product scope still requires that beyond run lifecycle recovery

## 2026-03-18 Europe/Budapest - Codex (Browser UX Polish Baseline)

- Objective: deliver the first coherent visual-system and responsive UX polish pass over the browser operator surfaces.
- Changes:
  - improved the dashboard with shared top navigation, stronger run/upload selection states, and more readable status tiles
  - improved run detail action guidance and recovery summaries without changing backend workflow scope
  - tightened queue, row-inspector, and artifact messaging so operators see concise summaries before raw JSON-like detail
  - preserved browser responsiveness across dashboard, run detail, review queue, row inspector, and artifact center
  - extracted shared operator-page chrome helpers in `backend/main.py` so the secondary browser pages no longer duplicate their navigation treatment by hand
- Files touched:
  - `backend/main.py`
  - `docs/BROWSER_OPERATOR_CONTRACT.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py` => passed
  - `.venv/bin/python` TestClient smoke => `/`, `/app`, `/runs/browser-recovery-smoke/view`, `/runs/browser-recovery-smoke/review`, `/runs/browser-recovery-smoke/review-rows/2/view`, and `/runs/browser-recovery-smoke/artifacts/view` all rendered successfully
- Known follow-up:
  - if needed, extract the repeated inline page styles into a more maintainable shared browser asset strategy in a later refactor

## 2026-03-18 Europe/Budapest - Codex (Browser Integration Cleanup)

- Objective: review the browser-phase integration seams and remove concrete lifecycle/state regressions before sign-off.
- Findings fixed:
  - stale review rows could survive reruns because review-state sync only appended flagged rows and never removed rows that were no longer `Review Required`
  - cancelled or abandoned runs could drift back to misleading nonterminal states because run refresh trusted `progress.json` over control state
- Changes:
  - review-state sync now rebuilds the flagged-row set from `output.xlsx` while preserving reviewer decisions only for still-flagged rows
  - run refresh now resolves effective lifecycle state from both `progress.json` and `control.json`, including `CANCELLED`, `PAUSED`, and `INTERRUPTED`
  - retry guidance now treats `INTERRUPTED` runs as recoverable in the same browser run-operations flow
- Files touched:
  - `backend/services/run_state_service.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py` => passed
  - `.venv/bin/python` smoke => confirmed `INTERRUPTED` state resolution, stale flagged-row removal after output change, and `CANCELLED` state resolution from control metadata

## 2026-03-18 Europe/Budapest - Codex (Browser Productionization Contract And Smoke Baseline)

- Objective: start the next post-browser implementation phase with a release-readiness contract and one executable browser smoke command.
- Changes:
  - added the browser productionization contract and execution plan documents for milestone `{spot} v0.4.3 Browser Productionization`
  - added `backend/browser_operator_smoke.py` as the repo-native smoke verification for auth, upload intake, run detail, review, artifacts, sign-off, recovery, and browser page renders
  - aligned project-management and README docs to the new productionization contract and verification command
- Files touched:
  - `docs/BROWSER_PRODUCTIONIZATION_CONTRACT.md`
  - `docs/BROWSER_PRODUCTIONIZATION_EXECUTION_PLAN.md`
  - `docs/PROJECT_MANAGEMENT.md`
  - `README.md`
  - `backend/browser_operator_smoke.py`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py backend/services/*.py backend/browser_operator_smoke.py` => passed
  - `.venv/bin/python backend/browser_operator_smoke.py` => passed with accepted upload intake, synthetic completed run, one review row, sign-off `accepted_with_conditions`, successful recovery endpoint call, and browser page render checks

## 2026-03-18 Europe/Budapest - Codex (Expanded Browser Smoke And Startup Alignment)

- Objective: deepen automated browser verification and align local appliance docs with the supported browser startup surface.
- Changes:
  - expanded `backend/browser_operator_smoke.py` to cover unauthenticated upload rejection, session retrieval, upload-record retrieval, run-state retrieval, filtered review queue, action-log growth, and non-retryable completed-run behavior
  - fixed `run_retry` so retry is only allowed for `FAILED`, `CANCELLED`, or `INTERRUPTED` runs, matching the browser recovery contract
  - updated local appliance runbook and client package docs so the browser dashboard and smoke command are part of the supported appliance delivery posture
- Files touched:
  - `backend/browser_operator_smoke.py`
  - `backend/main.py`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py backend/browser_operator_smoke.py backend/services/*.py src/*.py src/ensemble/*.py src/evaluation/*.py` => passed
  - `.venv/bin/python backend/browser_operator_smoke.py` => passed with `session_role=admin`, accepted upload intake, one review row, `retry_status=409` on a completed synthetic run, and browser page render checks

## 2026-03-12 Europe/Budapest - Codex

- Objective: align {spot} SSOT, runtime defaults, audit reporting, and public docs around the actual Apertus-first architecture.
- Changes:
  - promoted SSOT to `0.2` with explicit runtime and security defaults
  - made lane defaults derive from SSOT
  - added backend-qualified model-spec support for evaluation routing
  - preserved backward compatibility for legacy Ollama tags such as `qwen2.5:7b`
  - fixed resolved model-version reporting for MLX/Apertus runs
  - documented local-only security defaults and current architecture
- Files touched:
  - `ssot/SSOT.md`
  - `ssot/ssot.json`
  - `ssot/ssot.example.json`
  - `src/models.py`
  - `src/ssot_loader.py`
  - `src/defaults.py`
  - `src/lanes.py`
  - `src/classifier.py`
  - `src/pipeline.py`
  - `src/ensemble/ensemble_runner.py`
  - `src/excel_io.py`
  - `src/cli.py`
  - `src/__init__.py`
  - `backend/main.py`
  - `README.md`
  - `DESIGN.md`
  - `FOUNDATION.md`
  - `MONITORING_UI.md`
  - `CHANGELOG.md`
  - `docs/ARCHITECTURE.md`
  - `docs/INGESTION.md`
  - `docs/BRAIN_DUMP.md`
  - `docs/PROJECT_MANAGEMENT.md`
  - `docs/HANDOVER.md`
  - `docs/RELEASE_NOTES_0.3.0.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py` => passed
  - `python3 - <<... load_ssot/defaults ...` => SSOT `0.2`, policy model `mlx:mlx-community/Apertus-8B-Instruct-2509-4bit`, defaults aligned
  - `./.venv/bin/python -m src.cli classify --input samples/tev_apertus_mlx_classifier_smoke4.xlsx ... --run-id ssot-align-smoke --limit 1` => completed successfully
  - smoke artifact proof: `runs/ssot-align-smoke/integrity_report.json` shows `ssot_version=0.2`, `policy_profile=prompt-v0.2`, `model_version=mlx:mlx-community/Apertus-8B-Instruct-2509-4bit`
  - workbook proof: `/tmp/tev_ssot_align_smoke.xlsx` latest appended metadata shows `Model Version=mlx:mlx-community/Apertus-8B-Instruct-2509-4bit`, `SSOT Version=0.2`, `Pipeline Version=mvp-0.3.1`
- Known follow-up:
  - regenerate fresh benchmark and acceptance artifacts under the new `0.3.1` baseline
  - produce production rollout and investment plan from the now-aligned architecture baseline

## 2026-03-12 Europe/Budapest - Codex (Production Planning)

- Objective: convert the aligned `0.3.1` / SSOT `0.2` baseline into a client-ready production delivery plan.
- Changes:
  - added a {spot} production plan document grounded in the current Apertus-first architecture
- Files touched:
  - `docs/PRODUCTION_PLAN.md`
  - `docs/HANDOVER.md`
- Validation:
  - document content cross-checked against `ssot/SSOT.md`, `ssot/ssot.json`, `README.md`, and runtime files under `src/`
- Known follow-up:
  - produce dated client quote using confirmed hardware configuration and labor rate assumptions

## 2026-03-12 Europe/Budapest - Codex (Commercial Alignment)

- Objective: align the {spot} production plan with Sentinel Squad's Value Credit commercial model.
- Changes:
  - replaced day-rate style pricing assumptions with Value Credit packaging in the production plan
- Files touched:
  - `docs/PRODUCTION_PLAN.md`
  - `docs/HANDOVER.md`
- Validation:
  - production plan content cross-checked against the provided Sentinel Squad pricing rules and the {spot} production baseline
- Known follow-up:
  - attach final hardware pass-through quote once the client hardware configuration is fixed

## 2026-03-12 Europe/Budapest - Codex (Client Quote)

- Objective: produce a client-sendable commercial quote for {spot} using the Sentinel Squad Value Credit model and a subscription structure.
- Changes:
  - added `quote.md` with a hardware-backed monthly subscription proposal
  - bundled hardware, implementation recovery, and monthly product/management into one monthly price
- Files touched:
  - `quote.md`
  - `docs/HANDOVER.md`
- Validation:
  - quote values cross-checked against the current {spot} production plan and the live hardware pricing basis used in this session
- Known follow-up:
  - confirm final hardware procurement route before signature if the client wants a different machine specification

## 2026-03-12 Europe/Budapest - Codex (Master Brief)

- Objective: create one top-level document that explains {spot} end-to-end from goal through architecture, delivery model, and operating method.
- Changes:
  - added `README_BRIEF.md` as the master project brief
  - linked the brief from the main README documentation map
- Files touched:
  - `README_BRIEF.md`
  - `README.md`
  - `docs/HANDOVER.md`
- Validation:
  - brief content cross-checked against SSOT, runtime docs, production plan, and quote documents
- Known follow-up:
  - keep `README_BRIEF.md` updated whenever the SSOT or commercial model materially changes

## 2026-03-17 Europe/Budapest - Codex (Foundation Hardening Start)

- Objective: start the foundation-hardening pass needed to turn `{spot}` into a delivery-safe local appliance baseline.
- Changes:
  - added a dedicated hardening plan document with workstreams, release gates, and execution phases
  - added the first local appliance runbook for operator-facing local deployment flow
  - clarified in core docs that the standard runtime path is `drafter -> classifier` and that `judge` is only used on disagreement and evaluation paths
  - narrowed quote wording so the client-facing scope matches the implemented antisemitism-classification boundary
- Files touched:
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `README.md`
  - `README_BRIEF.md`
  - `docs/ARCHITECTURE.md`
  - `docs/PRODUCTION_PLAN.md`
  - `quote.md`
  - `docs/HANDOVER.md`
- Validation:
  - documentation changes cross-checked against current runtime behavior in `src/classifier.py`, `src/ensemble/ensemble_runner.py`, `src/pipeline.py`, and current SSOT files
- Known follow-up:
  - add preflight automation and install/bootstrap steps for local Apple Silicon delivery
  - refresh commercial documents further if subscription packaging becomes the sole client model
  - produce fresh smoke evidence package under the current baseline

## 2026-03-17 Europe/Budapest - Codex (Preflight Command)

- Objective: add a supported local-appliance preflight check so machine readiness can be verified before classification or UI startup.
- Changes:
  - added a CLI `preflight` command
  - added local checks for Apple Silicon architecture, virtual environment presence, SSOT validity, runtime dependency availability, loopback-only Ollama configuration, writable runs directory, disk-space headroom, and backend port bindability
  - documented the command in the main README and local appliance runbook
- Files touched:
  - `src/preflight.py`
  - `src/cli.py`
  - `README.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - pending local execution against the current workspace after implementation
- Known follow-up:
  - expand preflight to verify install/bootstrap state and model-weight availability more deeply if delivery requirements tighten

## 2026-03-17 Europe/Budapest - Codex (Bootstrap Command)

- Objective: add a supported local setup path so the appliance has a repeatable bootstrap flow in addition to preflight validation.
- Changes:
  - added a CLI `bootstrap` command
  - added local bootstrap logic for `runs/`, `logs/`, and `.venv/`
  - added optional `requirements.txt` installation and structured JSON output with next steps
  - documented bootstrap usage in the main README and local appliance runbook
- Files touched:
  - `src/bootstrap.py`
  - `src/cli.py`
  - `README.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - pending local execution against the current workspace after implementation
- Known follow-up:
  - add model-weight bootstrap guidance if the delivery process standardises local model storage paths

## 2026-03-17 Europe/Budapest - Codex (SPOT Namespace And Security Hardening)

- Objective: complete the next delivery-hardening step by moving the product-facing runtime namespace to `SPOT_*` and adding stronger production controls and audit outputs.
- Changes:
  - switched the primary runtime environment namespace from `TEV_*` to `SPOT_*`, while keeping temporary compatibility aliases in code
  - added `SPOT_PRODUCTION_MODE` support
  - added production-mode model-route allowlist enforcement for classification and evaluation paths
  - added backend production-mode restrictions to block evaluation start and reject unsupported classify payload keys
  - added `artifact_manifest.json` with per-artifact hashes for completed runs
  - added `disagreement_report.json` for disagreement and judge-path auditability
  - updated product-facing docs and security notes to refer to `{spot}` and `SPOT_*`
- Files touched:
  - `src/defaults.py`
  - `src/classifier.py`
  - `src/pipeline.py`
  - `backend/main.py`
  - `README.md`
  - `FOUNDATION.md`
  - `MONITORING_UI.md`
  - `CHANGELOG.md`
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py` => passed
  - `python3 -m src.cli bootstrap --project-root . --venv-path .venv --requirements requirements.txt --runs-dir runs --logs-dir logs --skip-install` => passed
  - `SPOT_PRODUCTION_MODE=1 .venv/bin/python -m src.cli preflight --ssot ssot/ssot.json --runs-dir runs --port 8765` => passed
- Known follow-up:
  - complete a fresh classification smoke run under the new artifact-manifest baseline once local model execution is available without blocking

## 2026-03-17 Europe/Budapest - Codex (Security Gap Closure)

- Objective: close the previously identified gaps in the SPOT delivery hardening work.
- Changes:
  - removed TEV runtime alias support and made `SPOT_*` the sole product runtime namespace
  - added production-mode SSOT path locking and full lane-route enforcement for classifier, drafter, and judge
  - added structured fallback reporting on classification results and workbook output
  - added workbook size, row-count, text-length, and null-byte guardrails
  - added explanation sanitisation to reduce prompt/control-text leakage into output files
  - tightened bootstrap to set restrictive local permissions on runtime directories and SSOT
  - tightened preflight to check locked SSOT path and local file permissions
  - tightened CLI behavior so production mode blocks evaluation runs and ensemble classification from the operator path
- Files touched:
  - `src/models.py`
  - `src/defaults.py`
  - `src/classifier.py`
  - `src/excel_io.py`
  - `src/pipeline.py`
  - `src/ensemble/ensemble_runner.py`
  - `src/cli.py`
  - `src/bootstrap.py`
  - `src/preflight.py`
  - `README.md`
  - `MONITORING_UI.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/HANDOVER.md`
- Validation:
  - pending post-change compile and preflight verification in this session
- Known follow-up:
  - complete a successful non-blocking classification smoke run to prove the new fallback and artifact outputs end-to-end

## 2026-03-17 Europe/Budapest - Codex (Client Package And Release Prep)

- Objective: produce a final client-facing package document from the aligned repository state and prepare the current baseline for release tagging.
- Changes:
  - added a consolidated client package document
  - linked the client package from the main README documentation map
- Files touched:
  - `docs/CLIENT_PACKAGE.md`
  - `README.md`
  - `docs/HANDOVER.md`
- Validation:
  - client package content cross-checked against `README_BRIEF.md`, `docs/PRODUCTION_PLAN.md`, `quote.md`, and current runtime/security baseline
- Known follow-up:
  - create and push the release tag for the aligned `0.3.1` baseline

## 2026-03-18 Europe/Budapest - Codex (Benchmark And Acceptance Pack)

- Objective: complete the local-hardware delivery pack with benchmark, UAT, and acceptance-evidence materials.
- Changes:
  - added a benchmark checklist for structured performance and audit validation on the target machine
  - added a UAT checklist for client-side acceptance testing on the local appliance
  - added an acceptance-evidence template so benchmark and UAT outcomes can be recorded consistently
  - linked the new benchmark and acceptance documents from the client package and main README
- Files touched:
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/CLIENT_PACKAGE.md`
  - `README.md`
  - `docs/HANDOVER.md`
- Validation:
  - content cross-checked against the local appliance runbook, client package, current `0.3.1` baseline, and current SSOT `0.2`
- Known follow-up:
  - execute the benchmark and UAT checklists on the target Apple Silicon delivery machine and archive the completed acceptance evidence with the client handover

## 2026-03-18 Europe/Budapest - Codex (Operational Acceptance Execution)

- Objective: execute the local operational acceptance phase on the target Apple Silicon machine and record concrete benchmark and UAT evidence.
- Changes:
  - executed repo-state, compile, bootstrap, and production preflight validation on the target machine
  - executed fresh acceptance benchmark, fallback, and evaluation runs under the current `0.3.2` workspace baseline
  - recorded the session outcome in the acceptance evidence template
  - tightened the benchmark and UAT checklists to require runtime input-guardrail compliance before execution
- Files touched:
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/HANDOVER.md`
- Validation:
  - `git status --short --branch` => clean `main...origin/main`
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py` => passed
  - `python3 -m src.cli bootstrap --project-root . --venv-path .venv --requirements requirements.txt --ssot ssot/ssot.json --runs-dir runs --logs-dir logs --skip-install` => passed
  - `SPOT_PRODUCTION_MODE=1 .venv/bin/python -m src.cli preflight --ssot ssot/ssot.json --runs-dir runs --port 8765` => passed
  - `SPOT_PRODUCTION_MODE=1 .venv/bin/python -m src.cli classify --input /tmp/spot_acceptance_primary_input.xlsx --output /tmp/spot_acceptance_primary_limit1.xlsx --run-id acceptance-primary-limit1-20260318 --language de --review-mode partial --ssot ssot/ssot.json --runs-dir runs --max-workers 1 --limit 1` => completed in `55s`; output and artefacts written, but workbook row shows `CLASSIFIER_FALLBACK_FAILED`
  - `SPOT_PRODUCTION_MODE=1 .venv/bin/python -m src.cli classify --input /tmp/spot_acceptance_empty_input.xlsx --output /tmp/spot_acceptance_fallback.xlsx --run-id acceptance-fallback-20260318 --language de --review-mode partial --ssot ssot/ssot.json --runs-dir runs --max-workers 1` => completed in `3s`; fallback visibility confirmed with `EMPTY_TEXT_FALLBACK`
  - `.venv/bin/python -m src.cli evaluate --input /tmp/spot_acceptance_primary_input.xlsx --ssot ssot/ssot.json --runs-dir runs --evaluation-run-id acceptance-eval-limit1-20260318 --language de --review-mode partial --single-model mlx://mlx-community/Apertus-8B-Instruct-2509-4bit --ensemble-models ollama://qwen2.5:7b,ollama://gemma2:9b,ollama://llama3.1:8b --max-workers 1 --limit 1 --progress-every 1` => completed in `3m15s`; single and ensemble artefacts written, but `disagreement_count=0`, so no `disagreement_report.json`
  - direct runtime probes on target machine:
    - local Ollama `gemma3:1b` JSON probe => success in `10.27s`
    - direct MLX Apertus probe => success in `18.77s`
- Evidence:
  - acceptance record: `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - primary benchmark artefacts: `runs/acceptance-primary-limit1-20260318/`
  - fallback artefacts: `runs/acceptance-fallback-20260318/`
  - evaluation artefacts: `runs/acceptance-eval-limit1-20260318/`, `runs/acceptance-eval-limit1-20260318-single/`, `runs/acceptance-eval-limit1-20260318-ensemble/`
- Operational findings:
  - `samples/sample_germany.xlsx` is not acceptance-safe under current runtime guardrails because row `257` exceeds the maximum supported `Post text` length of `10000`
  - the target machine passes bootstrap and preflight, and both Ollama and MLX are locally reachable, but the benchmark row still resolved via `CLASSIFIER_FALLBACK_FAILED`; clean primary-route semantic acceptance remains outstanding
  - evaluation execution succeeded, but no actual disagreement case was triggered in this session, so judge-path evidence remains incomplete
- Known follow-up:
  - rerun benchmark and UAT on an approved client workbook that satisfies the runtime input guardrails
  - capture at least one clean primary-route benchmark row without classifier fallback
  - capture at least one genuine disagreement case that emits `disagreement_report.json`
  - complete client/operator sign-off against the recorded acceptance evidence

## 2026-03-18 Europe/Budapest - Codex (Granite Drafter Routing)

- Objective: move the drafter primary route to IBM Granite Nano and support ordered drafter fallbacks.
- Changes:
  - changed the drafter primary runtime route to `ollama://granite4:350m`
  - changed the drafter fallback chain to `ollama://gemma3:1b` then `ollama://llama3.2:1b`
  - updated drafter runtime parsing so `fallback_model` can hold an ordered comma-separated fallback list for the drafter lane
  - updated SSOT defaults and product/runtime docs to reflect the new drafter routing
- Files touched:
  - `src/classifier.py`
  - `src/ssot_loader.py`
  - `src/defaults.py`
  - `ssot/ssot.json`
  - `ssot/ssot.example.json`
  - `ssot/SSOT.md`
  - `README.md`
  - `README_BRIEF.md`
  - `docs/ARCHITECTURE.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/RELEASE_NOTES_0.3.1.md`
  - `docs/GITHUB_RELEASE_v0.3.1.md`
  - `docs/HANDOVER.md`

## 2026-03-18 Europe/Budapest - Codex (Developer Readme And Version Surface)

- Objective: align the developer-facing handover file and promote the workspace baseline beyond the shipped `v0.3.1` release.
- Changes:
  - rewrote `READMEDEV.md` into a repo-specific developer handover for `{spot}`
  - promoted the workspace baseline to `0.3.2` and the pipeline baseline to `mvp-0.3.2`
  - updated active baseline references in the main brief, architecture, production, appliance, benchmark, UAT, acceptance, and client-package documents
  - added a `0.3.2` changelog entry while keeping `v0.3.1` as the latest shipped release
- Files touched:
  - `READMEDEV.md`
  - `VERSION`
  - `src/__init__.py`
  - `backend/main.py`
  - `README.md`
  - `README_BRIEF.md`
  - `CHANGELOG.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/ARCHITECTURE.md`
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/FOUNDATION_HARDENING_PLAN.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/PRODUCTION_PLAN.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile src/*.py src/ensemble/*.py src/evaluation/*.py backend/main.py backend/models/*.py backend/routes/*.py` => passed
  - direct file checks confirmed `VERSION=0.3.2`, `PIPELINE_VERSION=mvp-0.3.2`, backend app version `0.3.2`, and updated `0.3.2` baseline references in active docs
- Known follow-up:
  - execute the benchmark and UAT pack on the target Apple Silicon machine and record the evidence for client acceptance

## 2026-03-17 Europe/Budapest - Codex (Release Draft Package)

- Objective: complete the release-delivery package for the aligned `v0.3.1` baseline.
- Changes:
  - added a GitHub-ready release draft document with release title, executive summary, and full release body
- Files touched:
  - `docs/GITHUB_RELEASE_v0.3.1.md`
  - `docs/HANDOVER.md`
- Validation:
  - release draft cross-checked against `docs/RELEASE_NOTES_0.3.1.md`, `docs/CLIENT_PACKAGE.md`, and the pushed `v0.3.1` baseline
- Known follow-up:
  - publish the GitHub release text through the hosting UI if needed

## 2026-03-18 Europe/Budapest - Codex (Browser Startup Path And Acceptance Doc Alignment)

- Objective: finish the supported browser appliance startup contract and align the acceptance pack to the browser-era operator workflow.
- Changes:
  - added `start_browser_appliance.sh` as the supported local browser appliance entrypoint with default preflight execution
  - updated the main developer, operator, and client-facing docs to use the startup script instead of raw `uvicorn`
  - extended the acceptance evidence, benchmark checklist, and UAT checklist to explicitly capture browser startup, browser smoke, dashboard access, upload flow, review flow, and artifact retrieval
- Files touched:
  - `start_browser_appliance.sh`
  - `README.md`
  - `READMEDEV.md`
  - `docs/LOCAL_APPLIANCE_RUNBOOK.md`
  - `docs/CLIENT_PACKAGE.md`
  - `docs/ACCEPTANCE_EVIDENCE_TEMPLATE.md`
  - `docs/BENCHMARK_CHECKLIST.md`
  - `docs/UAT_CHECKLIST.md`
  - `docs/HANDOVER.md`

## 2026-05-05 Europe/Budapest - Codex (Native App Scaffold Spec)

- Objective: convert the learned `{reply}` native-shell pattern into a concrete `{spot}` implementation scaffold without prematurely writing app code.
- Changes:
  - added `docs/NATIVE_APP_SCAFFOLD_SPEC.md` as the file-by-file scaffold for a future `spot.app`
  - defined the exact phase-1 file set: Swift package, plist, build/install scripts, launch wrapper, app entrypoint, runtime supervisor, and native build handoff
  - documented the native-shell boundary clearly: `spot.app` should supervise the existing local appliance runtime, not replace the Python classification stack
  - documented required method names, bundle contents, local writable paths, launch environment expectations, UI scope, and validation gates
- Files touched:
  - `docs/NATIVE_APP_SCAFFOLD_SPEC.md`
  - `docs/HANDOVER.md`
- Validation:
  - documentation-only change; no code-path validation required
- Known follow-up:
  - implement the scaffold in the documented order once the native-app build milestone starts

## 2026-05-05 Europe/Budapest - Codex (Native App Scaffold Security Hardening)

- Objective: tighten the `{spot}` native-app scaffold so security requirements are explicit rather than implied.
- Changes:
  - expanded `docs/NATIVE_APP_SCAFFOLD_SPEC.md` with a dedicated security position, mandatory constraints, forbidden shortcuts, launch/auth rules, and native security validation gates
  - clarified that the goal is secure-by-default local behavior, not an impossible claim of `100% secure`
- Files touched:
  - `docs/NATIVE_APP_SCAFFOLD_SPEC.md`
  - `docs/HANDOVER.md`
- Validation:
  - documentation-only change; no code-path validation required
- Known follow-up:
  - enforce these constraints in the eventual `spot.app` scaffold and runtime supervisor implementation

## 2026-05-05 Europe/Budapest - Codex (Native App Scaffold Implementation)

- Objective: implement the first `{spot}` native-app scaffold in repo rather than leaving only planning docs.
- Changes:
  - added `app/spot-app` as a Swift 6 macOS 15 native shell package with `SpotApp`, `SpotCoreService`, and minimal workspace/control-center/settings views
  - added deterministic icon, bundle, and install scripts for `spot.app`
  - added `script/build_and_run.sh` as the native dev wrapper that writes native runtime config, builds the bundle, starts the bundled launcher, opens the app, and verifies `/auth/config`
  - added `docs/NATIVE_APP_BUILD_HANDOFF.md` as the native build/install/launch source-of-truth document
  - kept the Python local appliance as the runtime authority; the native shell supervises it instead of rewriting it
- Files touched:
  - `app/spot-app/Package.swift`
  - `app/spot-app/Info.plist`
  - `app/spot-app/build-icon.sh`
  - `app/spot-app/build-bundle.sh`
  - `app/spot-app/install-bundle.sh`
  - `app/spot-app/Scripts/generate_app_icon.swift`
  - `app/spot-app/Sources/SpotApp.swift`
  - `app/spot-app/Sources/SpotCoreService.swift`
  - `app/spot-app/Sources/SpotModels.swift`
  - `app/spot-app/Sources/SpotViews/SpotWorkspaceView.swift`
  - `app/spot-app/Sources/SpotViews/SpotControlCenterView.swift`
  - `app/spot-app/Sources/SpotViews/SpotSettingsView.swift`
  - `script/build_and_run.sh`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/HANDOVER.md`
- Validation:
  - `cd app/spot-app && swift package dump-package >/dev/null` => passed
  - `cd app/spot-app && swift build` => passed
  - `cd app/spot-app && ./build-bundle.sh` => passed; bundle written to `app/spot-app/dist/spot.app`
  - `cd app/spot-app && bash -n ./build-icon.sh && bash -n ./build-bundle.sh && bash -n ./install-bundle.sh && plutil -lint ./Info.plist` => passed
  - `bash -n ./script/build_and_run.sh` => passed
  - `bash ./script/build_and_run.sh --verify` => passed; `spot.app runtime ready on 127.0.0.1:8765`
- Known follow-up:
  - the native shell still opens the browser operator surface for the real review workflow; a fully native review workspace remains future work
  - production install and first-run config UX for native runtime values remain future hardening work

## 2026-05-05 Europe/Budapest - Codex (Native App Config Bootstrap Hardening)

- Objective: continue the `{spot}` native scaffold by reducing first-run ambiguity around native runtime configuration.
- Changes:
  - taught `SpotCoreService` to create a first-run `native-runtime.env` template automatically under `~/Library/Application Support/spot`
  - added native UI actions to open or rewrite that config template from the control-center and settings surfaces
  - tightened dev-wrapper permissions so native config is written as `0600` and runtime directories are created with `0700`
  - aligned `docs/NATIVE_APP_BUILD_HANDOFF.md` with the new config-template and permission behavior
- Files touched:
  - `app/spot-app/Sources/SpotCoreService.swift`
  - `app/spot-app/Sources/SpotViews/SpotControlCenterView.swift`
  - `app/spot-app/Sources/SpotViews/SpotSettingsView.swift`
  - `script/build_and_run.sh`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/HANDOVER.md`
- Validation:
  - `cd app/spot-app && swift build` => passed
  - `bash -n ./script/build_and_run.sh` => passed
  - `bash ./script/build_and_run.sh --verify` => passed; `spot.app runtime ready on 127.0.0.1:8765`
- Known follow-up:
  - production install should eventually replace the template/default access-code story with a deliberate first-run setup flow

## 2026-05-05 Europe/Budapest - Codex (Native Health Contract Cleanup)

- Objective: continue the `{spot}` native scaffold by replacing the opportunistic auth-config readiness probe with a dedicated loopback health contract.
- Changes:
  - added `GET /api/health` to `backend/main.py` for native runtime readiness probing without depending on auth configuration semantics
  - switched the native shell and dev wrapper from `/auth/config` to `/api/health`
  - updated the native build handoff document to reflect the dedicated health endpoint
- Files touched:
  - `backend/main.py`
  - `app/spot-app/Sources/SpotModels.swift`
  - `app/spot-app/Sources/SpotCoreService.swift`
  - `script/build_and_run.sh`
  - `docs/NATIVE_APP_BUILD_HANDOFF.md`
  - `docs/HANDOVER.md`
- Validation:
  - `python3 -m py_compile backend/main.py` => passed
  - `cd app/spot-app && swift build` => passed
  - `bash ./script/build_and_run.sh --verify` => passed; `spot.app runtime ready on 127.0.0.1:8765`
- Known follow-up:
  - native runtime summary can later consume richer health payload fields if the backend grows a fuller appliance health model

Cockpit report workflow verification (2026-11-08): 81 model-free regression tests passed; production preflight passed 54 checks with zero errors (one expected occupied-port warning while the installed app was running; inference was not rechecked). Native bundle built and installed at `/Applications/spot.app`. The installed UI showed the preserved German comparison at 26.7% (8/30), all 30 cases awaiting decision, and the human decision/PDF controls. Current Operator role correctly leaves decision/export controls disabled with a Reviewer access link. No real sample decisions or threat exports were created. A synthetic three-page Unicode PDF was visually checked for pagination and readable layout.

Full workbook system test started at the user’s request: `german-full-system-20261108-160954`, upload `upload-1794150590-93fd44c2`, German language, full human review, no row limit. Intake accepted all 62,024 posts with zero quarantined/rejected rows; 125 segments. Installed cockpit showed PROCESSING and the first saved case under Reports. Original workbook and prior acceptance runs retained. No human case decisions were made. This is an active long-running workload, not a completed evaluation or acceptance decision.

Reviewer queue update verified (2026-11-08): 84 model-free regressions passed, including exclusive bucket transitions, follow-up separation, oldest-created ordering/ties, filtering across pages, pagination clamping and new arrivals. Native Swift build, bundle/install, shell syntax and Info.plist checks passed. Installed UI verified Row 3 selected automatically in Waiting for review and the user’s saved Row 2 only in Not antisemitic; temporary unsaved note survived Refresh Queue and was then removed without saving. Full German run was safely suspended for installation and recovered to PROCESSING; 218 canonical cases and the original single user decision verified intact after restart. No additional real human decisions were made.

Exception-only review correction (2026-11-08): the full German run was mistakenly started in full mode, and Review queued all undecided posts. Review now queues only canonical `review_required` exceptions; confident results appear in Automatic with no implied human confirmation. Intake labels partial mode as Automatic / review exceptions, and full as Manual review / every post. Generative drafter normalization was replaced by deterministic whitespace-only preparation: a three-post local reproduction showed the legacy model changed all three texts (1,028→65, 520→512, and 1,964→84 characters), while deterministic preparation preserved every source. Original stored evidence was already protected by rejection and fallback to the original.

The stopped German run was converted to partial mode with `review_routing_service.reconcile_exception_review`: 411 existing rows, 368 verified source-preserving drafter recoveries, 275 genuine review exceptions, 136 eligible automatic results (one has the user’s existing human decision). The original human decision, audit history, and classification evidence were retained; a SQLite backup, previous run record and per-row routing explanation were saved under the run’s `review_policy_history/`. Only review_required and run policy changed. Historical warning flags remain as evidence; current routing and future workbook Review Required cells use canonical review state. Low confidence (<0.65), soft signals, malformed/missing analysis, model disagreement and failed quality checks continue requiring review. Numeric confidence alone does not bypass these checks. Automatically classified threats remain distinct from human-confirmed threats; official confirmed PDF export still requires an explicit human confirmation.

Installed exception-only workflow verification: 89 regression checks passed; native build/bundle/install and syntax/plist checks passed. Installed UI showed Waiting for review and Automatic buckets separately, a reason for each queued exception, and the original Row 2 human decision intact. All 411 original canonical rows matched a full before/after fingerprint excluding only the intentionally changed review_required bit; decision, history and export records matched exactly. The run recovered to PROCESSING in partial mode and produced 5 new results with zero new preparation warnings. At verification: {'total': 416, 'waiting': 278, 'automatic': 137, 'follow_up': 0, 'confirmed_threat': 0, 'false_alarm': 1}. Production preflight passed with 54 checks and zero errors; occupied-port warning expected while the cockpit was running. No actual human case decisions were added or modified by the agent.

Independent-resolution improvement (2026-11-08): SSOT 0.3 / prompt-v0.3-independent-checks activates schema-constrained Qwen 2.5 7B, Gemma 2 9B independent verification, and Llama 3.1 8B quality checks. The old snapshot had 281 review-required rows among 419: 223 second-pass markers, 221 soft-signal review flags, 93 invalid metadata, 47 unstructured outputs (overlapping causes). Source-exact evidence validation replaced the previous single-token overlap acceptance. One bounded structured retry retains both responses. A model cannot grant itself an automatic resolution marker. Automatic completion requires distinct model identities, >=0.85 independent classifier scores, matching categories, a third distinct model PASS >=0.85, no unresolved failure/context flags, source-bound audit traces and exact source evidence for positive classifications. Confidence is the minimum independent score, not the maximum. Full manual-review mode remains available. Oversized prompts fail explicitly instead of being silently truncated.

Controlled pilot: 9/12 oldest waiting cases passed independent checks and were applied; three stayed human exceptions. All 30 balanced German reference posts stayed exceptions under the stricter checks; reference agreement was 9/30, so no taxonomy accuracy improvement or formal acceptance is claimed. Diagnostic evidence and recipes are under `runs/automation-investigation-20261108/`. The pilot is small and ordered, not a prevalence estimate.

A resumable automatic recheck plan now covers 420 earlier machine-analyzed rows and skips the single saved human decision. Machine replacements are transactional, retain the entire previous canonical row in `analysis_revisions`, and refuse to overwrite a human decision or changed evidence. The cockpit shows recheck progress, independent answers/quality results, and Earlier analyses retained. Unfinished notes survive refresh and background rechecks. A full DB backup and preservation baseline precede activation. Installed UI verified automatic Row 3, its previous warnings, preserved human Row 2 and the next waiting exception. At verification all 421 source rows were unchanged, the complete human-reviewed row/decision/history/export records matched the baseline exactly; 16 cases checked, 12 resolved automatically, 404 still scheduled. The live run is PROCESSING: it finishes rechecking prior machine results, then continues the full workbook. 97 regressions passed, native build/install checks passed; production preflight: 49 checks, 0 errors, one expected occupied-port warning. No new real human decisions were made.

Automatic-pending queue separation verified (2026-11-08): Review now defaults to Needs your review and offers a distinct Automatic checks pending bucket. The durable row-level completion markers gate the entire run before pagination. Previous automatic results scheduled for recheck are also pending until finished. A saved human decision takes precedence. Pending cases show no-action-needed text, disabled decision controls, and an API conflict if a premature decision is attempted; pending/ready tokens differ so a stale pre-check view cannot save after completion. Reports and dashboard totals use the same split. Tests cover unresolved/successful completion transitions, page-wide filtering, human precedence, paused plans, incomplete completion state, invalid plans, stale tokens and dashboard totals. 99 regressions passed; native build/bundle/install, syntax/plist, and production preflight passed (49 checks, no errors, one expected occupied-port warning). Installed UI verified both buckets and left the oldest completed exception selected. Live verification: {'total': 421, 'waiting': 77, 'automatic_pending': 300, 'automatic': 43, 'follow_up': 0, 'confirmed_threat': 0, 'false_alarm': 1}; recheck {'state': 'running', 'total': 420, 'processed': 120, 'resolved': 43, 'remaining': 300}. The saved human decision/history, all 421 original source rows, and completed recheck markers were preserved. The run resumed in PROCESSING.
