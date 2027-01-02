# Changelog

## Unreleased — Hungarian `hu11` & German `p8` full 2025 deliveries complete + 8-language baseline & macOS UI (2026-12-14..2027-01-01)

- **Needs you: alarm when nothing can run because of pauses (`checker/home.py`, journal 346, 2027-01-01, Claude):** new red item "Nothing is being judged: all open work waits behind a pause" when work is left but every open round waits behind a language or job pause (15-25 Dec 2026: German stayed paused after Hungarian finished, and ten days passed with nothing judged). Shows rows left, when the last row was judged, what holds it, and a one-click resume when one pause is to blame. 4 new tests, 243/243 pass; live at once, no restart.

- **Romanian (`ro2`, `1,844` rows) & Russian (`ru2`, `4,540` rows) full 2025 baselines 100% complete & packaged (`journals #345, #349`, 2027-01-01..02):**
  - **Romanian (`ro-124a5d87c3`, `p8-ro2-368cc9c3c9ec`):** `1,844 / 1,844` (`0` failed, `503` AS / `1,341` NA, `97.5%` quotes, `1.8%` unsure); verified `experts-check` baseline package built at `spot_box/check/client/ro_baseline-2025_2027-01-01/` (`journal #345`, `12/12` PASS).
  - **Russian (`ru-2389e6cf4b`, `p8-ru2-5dab43c12c27`):** `4,540 / 4,540` (`0` failed, `2,905` AS / `1,635` NA, `96.4%` quotes, `1.1%` unsure); verified `experts-check` baseline package built at `spot_box/check/client/ru_baseline-2025_2027-01-02/` (`journal #349`, `12/12` PASS).
  - **Spanish (`es-2bc407dcc6`, `p8-es2-af905392fef1`):** `722 / 722` (`0` failed, `463` AS / `259` NA, `97.4%` quotes, `3.0%` unsure); packaging held by copied-instructions safeguard on `8` rows (`es-20261226-51a360a83d` rows `290–341` echoing a 26-word `jázaros` sentence from `es.language.txt`), awaiting owner go-ahead for `es3`.

- **German (`de-c2b7ed1825`, `p8-9d82fdda60fd` at `12,288`) 100% complete & full 62,024-row released delivery package built (`journal #341`, 2027-01-01):**
  - Completed all **125 / 125** German groups (`62,023 / 62,024` rows uniformly judged by `p8-9d82fdda60fd` at `num_ctx=12288`; `13` blank source rows + `1` persistent 68-char cut-off row in `pos32001-32500` `row_no=12` = `14` `not_assessed`).
  - Final stats across `62,010` assessed rows: **`13,964` antisemitic (`22.5%`)** (`9,871` Anti-Israel, `1,402` Classical Antisemitism, `1,337` Conspiracy Theories, `1,163` Holocaust Denial, `106` Latent Antisemitism, `85` Anti-Judaism), **`48,046` Not Antisemitic (`77.5%`)**, `2,734` unsure (`4.4%`), and **`61,372 / 62,010` (`98.97%`)** verbatim quotes found.
  - Built and independently verified full released delivery package `spot_box/check/client/de_full-2025_2027-01-01/` (`journal #341`, built in `37 s`): `spot_german_full-2025-categorised_2027-01-01.xlsx` (`36.97 MB`, SHA-256 `e4635d4120bf4be0…`, `12/12` checks PASS, `1,984,768/1,984,768` added cells non-empty, `0` forbidden model/runtime names), matching `.evidence.pdf`, and covering `.docx` delivery letter.
  - Remaining 6 baseline languages (`ar`, `en`, `es`, `ro`, `ru`, `fr` — `231` rounds / `113,958` rows) rolled straight into round-robin automatically with `checker doctor` **`13/13` green**.

- **macOS app 0.6.12 (build 16) — coherent live-version progress & batch counters during re-judges (`app/macos/Sources/SpotModels.swift`, `SpotWorkspaceView.swift`, `SpotLiveProcessStripView.swift`, `SpotControlCenterView.swift`, 2026-12-29):**
  - When a job is re-judging rows on a newer live version (`olderRows > 0 && workLeft > 0`), `LIVE VERSION ROWS`, `ROW PROGRESS`, `DELIVERED BATCHES`, `SEGMENT QUEUE`, the job picker, top runtime badge, live strip, and Control Center now track the **live version** (`displayProcessed` + `displayDeliveredBatches` so `delivered + in work + queued == total` and `progress%` matches `ETA` and `ROWS TO JUDGE`), while noting older-version counts in the subline and suppressing flat historical `0.0%` sparklines.

- **Hungarian `hu11` (`p8-hu11-ad160feccc90`) 100% complete, owner-released (`journal #318`), and full 12,739-row 2025 delivery package built (`journal #319`, 2026-12-27):**
  - Completed all **26 / 26** Hungarian groups (`12,739 / 12,739` rows, `100%` `p8-hu11-ad160feccc90`, `0` failed rows): `4,700` antisemitic (`36.9%` of `12,726` assessed: `2,108` Classical Antisemitism, `1,190` Anti-Israel, `969` Conspiracy Theories, `231` Holocaust Denial, `143` Latent Antisemitism, `59` Anti-Judaism), `8,026` Not Antisemitic (`63.1%`), `13` empty/not assessed, `335` unsure (`2.6%`), and **`12,464 / 12,726` (`97.94%`)** verbatim quotes found.
  - Recorded owner release in `checker/languages/hu.json` (`journal #318`, `tested: true`) and built verified full delivery package `spot_box/check/client/hu_full-2025_2026-12-27-2/` (`journal #319`): `spot_hungarian_full-2025-categorised_2026-12-27.xlsx` (`9.62 MB`, SHA-256 `11aa192f620f34f9…`, `12/12` verification checks PASS, `0` empty added cells across `407,648` cells, `0` `"No test figures"`, `0` model/runtime names), matching `.evidence.pdf`, and covering `.docx` delivery letter.
  - **Fixed cross-workbook `openpyxl` style bug & 30× speedup in `checker/packages.py`:** `_import_style` now registers source cell styles (`font`, `fill`, `border`, `alignment`, `number_format`, `protection`) inside the target workbook's stylesheet instead of copying raw `_style` indices across workbooks (which crashed `wb.save()` with `IndexError: list index out of range` on multi-alignment source sheets), and pre-fetches `first_judged` timestamps in a single SQLite query instead of 12,739 full-table scans (building & verifying 12,739 rows in `<10 s`). Added regression test `test_merged_package_preserves_rich_source_styles`.
  - **Queue priority & German focus:** Hungarian (`hu-a98dc868fa`) ran first (`priority 2`) to completion; **German (`de-c2b7ed1825`, `priority 1`)** is now running continuously at full speed (`18/125` groups done, `107` rounds / `52,914` rows left) ahead of the other 6 baseline languages.

- **macOS app 0.6.11 (build 15) — responsive multi-language grid layout (`app/macos/Sources/SpotViews/SpotHomePanels.swift`, `SpotQueueWorkspaceView.swift`):**
  - Replaced the single-row `HStack` of `Capsule` language pills in `SpotHomePanels.languagesLine` with an adaptive `LazyVGrid` (`minimum: 280`) of two-line rounded cards (`name`, monospaced live version, non-truncating `Pause`/`Resume` button on line 1; run + release state on line 2), eliminating squished mid-word wrapping and `"P..."` button truncation with 8 active languages.
  - Replaced the single-row `HStack` of 200 pt language turn pickers in `SpotQueueWorkspaceView.shareRow` with an adaptive `LazyVGrid` (`minimum: 220`) so all 8 language share controls wrap cleanly without horizontal overflow.

- **All 6 remaining 2025 full client workbooks ingested & activated into the live 8-language round-robin baseline (`journals #291–#296`, 2026-12-26):**
  - Pre-ingest SQLite backup saved at `runs/checker/backups/checker-20261226-190342.sqlite3` (`301.1 MB`).
  - Ingested all 6 remaining client sources via `checker --by owner ingest ... --kind client --sender client --purpose "Full 2025 baseline run"` (`113,958` rows / `231` groups of 500):
    - `es-2bc407dcc6`: `Spanish_2025_Filtered_Sent to AI.xlsx` (`722` rows, `660` unique, `2` groups, live `es2`)
    - `ro-124a5d87c3`: `Romanian_2025_Filtered_Sent to AI.xlsx` (`1,844` rows, `1,109` unique, `4` groups, live `ro2`)
    - `ru-2389e6cf4b`: `Russian_2025_Filtered_Sent to AI.xlsx` (`4,540` rows, `2,111` unique, `10` groups, live `ru2`)
    - `ar-423d09d917`: `Arabic_2025_Filtered_Sent to AI.xlsx` (`9,971` rows, `5,756` unique, `20` groups, live `ar2`)
    - `en-1b4b51b178`: `English_2025_Filtered_Sent to AI.xlsx` (`13,029` rows, `9,979` unique, `27` groups, live `en2`)
    - `fr-5f3bfb5940`: `French_2025_Filtered_Sent to AI.xlsx` (`83,852` rows, `82,075` unique, `168` groups, live `fr2`)
  - Activated all `231/231` backlog groups directly via `Service.take_in()` (`0` remaining backlog) so SPOT's round-robin scheduler rotates immediately across all **8 client sources** (`de`, `ar`, `en`, `es`, `ro`, `ru`, `fr`, `hu` — `354` open rounds / `174,303` remaining rows of `188,721` total baseline rows). Verified `checker doctor` **`13/13` green** (`211 GB` free).

- **All remaining 2025 language 150-post samples completed, audited in full, and trained back into governed candidates (`es2`, `ro2`, `ru2`, `fr2`, `en2`, 2026-12-25):**
  - **Spanish (`es1` → `es2` `p8-es2-af905392fef1`, verified `150/150`):** `es1` (`98.7%` quotes, `0` failed) caught 6 everyday Spanish false alarms (`Kike` Spanish name for Enrique + 5× `narizón`/`narizona` teasing/Argentinian banter), `antisionismo` polarity inversion, `Intifada ROCK` café poster, `solución final` non-Jewish metaphor, and missed `Sionazismo.` / `SIONISTAS HDP`. **`es2` verification (`es-20261225-7e02125100-r2`) passed `150/150` (`0` failed, `98.7%` quotes) and hit 14/14 targeted fixes.**
  - **English (`en2` `p8-en2-928c11e1891a`, verified `150/150` across `r3`+`r4`):** `r4` finished `85/85` (`98.8%` quotes, `0` failed); confirmed fixes on `J3ws` clickbait link (`unsure`), `#jewcrazy @omeradam`, `#hookednose`, and `"Anti-Zionism is the new racism"` polarity inversion.
  - **Romanian (`ro1` → `ro2` `p8-ro2-368cc9c3c9ec`, journals `266–268`):** `ro1` finished `150/150` (`96.7%` quotes, `0` failed); `ro2` fixes Codreanu-insult (`secătură`) false alarm, Holocaust-denial-observer false alarm, and adds `Planul Kalergi` / `mafia kazară` conspiracy coverage.
  - **Russian (`ru1` → `ru2` `p8-ru2-5dab43c12c27`, journals `269–271`):** `ru1` finished `150/150` (`98.0%` quotes, `0` failed); `ru2` fixes 7 pro-Jewish / October-7-mourning / anti-antisemitism false alarms (incl. `"Ложь и Холокост"` Scarlett Johansson article, Zionism/anti-Zionism quote polarity, condemning textbook erasure, anti-Hamas vs antisemitism separation) plus `#жиды #гои #заговор` and criminal-haven stereotype misses.
  - **French (`fr1` → `fr2` `p8-fr2-0349aea743b6`, journals `272–274`):** `fr1` finished `150/150` (**`99.3%` quotes**, `0` failed); `fr2` fixes 7 pro-Israel / French-domestic false alarms (LFI/Rima Hassan Nazi critiques, `"combien de Juifs à Gaza"` pro-Israel defense, domestic TV boycott, hallucinated `"Makhzen"` dogwhistle = Moroccan government) plus hostile `feuj` idiom (`les feuj te l'ont mise`).
  - Promoted all 6 verified v2 language packs to live (owner-approved; all v1 packs archived in `history`, all 6 remain `tested: false` / unreleased until client reference checks): **`ar2` (`99.3%` quotes)**, **`es2` (`98.7%` quotes, 14/14 fixes)**, **`en2` (`98.8%` quotes `r4`)**, **`ro2` (`150/150`, `0` failed, `96.7%` quotes, fixed `r028`/`r064`/`r065`)**, **`ru2` (`150/150`, `0` failed, `99.3%` quotes, fixed `r039`/`r064`/`r119`/`r123`/`r016`/`r136`)**, and **`fr2` (`150/150`, `0` failed, `99.3%` quotes, fixed `r084`/`r086`/`r098`/`r105`/`r119`/`r127`/`r135`/`r138`)**.

- **Owner promotions (`hu11` & `ar2`), German resumed, and remaining 2025 language calibration samples queued (`checker/languages/hu.json`, `checker/languages/ar.json`, 2026-12-25):**
  - Promoted **`hu11` (`p8-hu11-ad160feccc90`)** to live Hungarian (`decision_journal #227`, `override: false`, `--rejudge-done`), re-planning all 26 Hungarian groups in file order (`11,760` rows); Hungarian stays unreleased until owner release.
  - Promoted **`ar2` (`p8-ar2-fdc3a7161b73`)** to live Arabic (`override: true`, `ar1` moved to `history`; verified at `149/150` = `99.3%` quotes, `0` failed; stays untested/unreleased until client reference check).
  - Resumed **German (`de`)** (`125` rounds / `62,024` rows at `num_ctx=12288`) — `checker doctor` now passes **13 of 13 checks**.
  - Queued remaining 4 calibration samples (`es1`, `ro1`, `ru1`, `fr1` — 150 rows each, `--test`) plus `en2` recovery round (`en-20261214-0ad7dd009e-r4`, 85 remaining rows, `--candidate`) ahead of normal client work (`~1.7 h` total).

- **Hungarian `hu11` unseen held-out verification, 100% 26-group `hu10` completion & `hu_test-200_2026-12-22` client package (`checker/languages/hu.json`, 2026-12-15..22):**
  - **`hu11` (`p8-hu11-ad160feccc90`) passed all 6 of 6 unseen held-out marks (`hu-20261211-9933b0bba7-r3`, `journal #227`, `837/837` judged, `0` failed at 12,288, `2.2%` unsure, `98.1%` quotes found):** `667/837` (`79.7%`) overall binary agreement (`79.8%` on shared 830 vs `hu10`'s `79.0%`), and **`532/623` (`85.4%`) binary / `474/623` (`76.1%`) exact** on TEV's named human experts (`Istvan_User` + `Nora_User`, `+1.1 pp` binary and `+2.0 pp` exact over `hu10`; `Anti-Israel` exact precision rose from `83.2%` to `88.2%`).
  - Updated `checker/languages/hu.json` `trust.measured_with` with `hu11`'s real 837-post unseen held-out figures (keeping `tested: false`, `released: []`, and live `hu10` untouched pending owner promote/release decisions).
  - All 26 groups of `Hungarian_2025_Filtered_Sent to AI.xlsx` (`12,739/12,739` rows = `100.0%`) finished judging under live `hu10` (`0` failed; held until release).
  - Built, verified (`19/19` checks, `0` "No test figures", `0` model/runtime names in PDF, SHA-256 `ce9f0a2a5b99297d…`, Tab 2 exact 200/200 match), and registered 4-file client package `spot_box/check/client/hu_test-200_2026-12-22/` (`journal #238`) over 200 fresh unseen Hungarian posts (`ID 118–11,936`, zero overlap with TEV DB, first-500, or previous 200-row packs) judged by `hu11` (`45` antisemitic, `4` unsure, `0` failed).

- **Hungarian annotator-segmented audit & `hu11` candidate (`p8-hu11-ad160feccc90`, 2026-12-15):**
  - Audited `hu10` on `client-hu-database-20261211` (`part='practice'` strictly; `held_out` kept untouched) segmented by TEV annotator (`Processed By` in `Hungarian_2025_Categorized.xlsx`): on **named human experts** (`Istvan_User` 85.8% on 2,843 rows + `Nora_User` 89.7% on 87 rows = **`85.9%` binary / `75.2%` exact** on `2,934` rows, balanced 43.3% vs 42.0% positive rate), `hu10` already exceeds the 85% binary mark; the pooled 79.0% figure is pulled down solely by positive-only `Abel_User` (`100%` antisemitic, 75.3% agreement) and `(blank)` (`100%` antisemitic, 45.1% agreement) rows.
  - Audited all 8 top named-expert practice confusion clusters and live 2025 frequencies (`n=12,058`), then created governed candidate **`hu11` (`p8-hu11-ad160feccc90`, journals `213–215`)** branched from `hu9` (incorporating all TEV 2026-12-11 answers: `(((they)))`, `gój/goyim`, `holovallás`, `🍉`, `finánctőke/karvalytőke`, `Judapest` main-content, `cionista` context, Soros hints), preserving `hu10`'s low-unsure `Titles and fragments` rule, and training back 8 verified fixes: Hungarian Jewish community media/rabbis (`Heti TV`, `Neshama TV`, `Köves Slomó` — 22 live false alarms), `"lopott zsidó villa"` / `"ellopott zsidó vagyon"` grammar guard, Oct 7 Hamas-condemnation & WWII-site/internal-protest guards, mainstream Hungarian news YouTube clips (`444.hu`, `HVG`, `Telex`, `Index`, `ATV`) & self-deprecating Jewish irony, partisan `"patkány"` guard (583 live rows), tighter `Anti-Israel` recall (apartheid/genocide premise even when separating Jews/Zionists, cheering attacks on Israel, misspelled charge words `mézárlás`/`népírtás`), `Rózsadombi paktum` conspiracy myth (28 live rows), and `#zsici` slur.
  - Queued governed 300-row practice validation (`hu-20261215-72b863532c`, `--part practice --max-practice 300 --no-baseline`) with structured pass marks and automatic lesson recording while keeping `held_out` untouched. Also verified `ar2` (`ar-20261214-95c2319cf5-r2`) completed at **`149/150` (`99.3%`)** quotes found with `0` failed and fixed all audited `ar1` failure modes.

- **Arabic & English 150-post audit, Arabic/underscore quote folding, and `ar2` / `en2` candidates (2026-12-15):**
  - **Arabic orthographic & hashtag-underscore quote folding (`checker/verdict.py`, `checker/tests/test_checker.py`):** `_WORD` now splits on underscores (`[^\W_]+`), `_fold_word` folds Arabic alef hamza (`أإآٱ→ا`), taa marbuta (`ة→ه`), alef maqsura (`ى→ي`), hamza seats, diacritics, and tatweel inside `_aligned_passage` while returning the post's exact verbatim substring (`QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST`); added negation guards for all 8 languages (`de, en, hu, ar, fr, es, ru, ro`). Lifts Arabic `ar1` quote grounding from `141/150` (`94.0%`) to `147/150` (`98.0%`) while still rejecting genuine word inventions.
  - **Arabic `ar2` candidate (`p8-ar2-fdc3a7161b73`, live `ar1` untouched, journals `199–201`):** trained back from all 150 `ar1` rows (`ar-20261214-95c2319cf5-r1`): consistent `Anti-Israel` handling for `"terrorist state"` / `"down with Israel"`, Telegram trailing channel-footer false-alarm guard, intra-Arab political abuse & non-Jewish metaphor guards, Holocaust-rescuer/history false-alarm guard, Arabic filter-evasion spellings (dotless/split letters) & deadly-attack celebration rule, bare-title/fragment `unsure` rule, and `Conspiracy Theories` vs `Anti-Israel` lobby boundary.
  - **English `en2` candidate (`p8-en2-928c11e1891a`, live `en1` untouched, journals `203–205`):** trained back from all 150 `en1` rows (`en-20261214-0ad7dd009e-r1` + `r2`, where `r2` ran at `79/80 = 98.8%` quotes found, `0` failed): fixed `"Anti-Zionism is racism"` polarity inversion, stance guards for condemning `6MWE`/`271k`/`holohoax`/`Shylock` and historical fascist quotes, intra-Jewish/pro-Israel argument guard, bare `J3ws` video-link `unsure` rule, pop-culture/self-deprecating (`#hookednose`) false-alarm guards, and historical Balfour/Rothschild reference note.
  - Full contract test suite passes `394/394` (`234` checker + contract tests + `160` legacy regressions).

- **Ellipsis quote-grounding & distinct-post quote check fixed (`checker/verdict.py`, `checker/checks.py`, `checker/tests/test_checker.py`, 2026-12-15):**
  - Diagnosed the `2026-12-15 00:15:04` safeguard pause across Hungarian groups 25 (`hu-20261210-199db8c78d-r5`, stopped at 150/500 with `quotes not found: 13/150` from only 5 distinct long posts, two repeated 6× and 4×) and 26 (`hu-20261210-e85bb2a93e-r5`, stopped at 50/239 with `quotes not found: 8/50` from only 4 distinct posts, 5/8 verbatim quotes rejected solely because post-native `...` produced a 1-word adjacent fragment).
  - Replaced `_joined_passages` with `_ground_joined` in `checker/verdict.py`: allows ellipsis-joined passages with ≥ 4 total words and ≥ 1 part of ≥ 3 words (supporting short fragments next to post-native `...`), aligns per-part passages (≥ 4 words) monotonically so minor drift in one long part does not discard a grounded excerpt, strips leading/trailing ellipsis, and still rejects trivial `"the ... and"` spoofing.
  - Updated `quotes_come_from_the_post` in `checker/checks.py` (`evaluate` and `running_problems`) to deduplicate by `same_post`, so duplicated long campaign posts cannot multiply one quote mismatch past the 8% threshold.
  - Added regression tests (`393/393` tests pass in `script/verify-contracts.sh`).
  - Planned 3 recovery rounds (`en-20261214-0ad7dd009e-r2` 80 rows `--test`, `hu-20261210-199db8c78d-r6` 350 rows, `hu-20261210-e85bb2a93e-r6` 189 rows), cleanly reloaded `com.spot.checker` between rows (zero lost rows), and resumed judging.
  - Confirmed `ar-20261214-95c2319cf5-r1` (`ar1` 150-post sample) completed cleanly overnight (`150/150`, 0 failed, 94% verbatim Arabic quotes matched) and `com.spot.daily-backup` ran cleanly at `00:45:02` (`checker-20261215-004502.sqlite3`).

- **Safeguard streak bug fixed for unreleased languages (`checker/control.py`):**
  - `bad_batches_in_a_row` now resets the failure streak when a completed batch fails **only** `RELEASE_CHECKS` (a healthy batch on an unreleased language), preventing false 2-in-a-row safeguard pauses across stops separated by many clean batches (caught on Hungarian group 20 `hu-20261210-eaeb22162c-r5`, where 15 straight clean `hu10` groups had been skipped).
  - Planned recovery round `hu-20261210-eaeb22162c-r6` (415 pending rows), restarted `com.spot.checker` cleanly to load the fix, resumed judging, and queued the first two 150-post sample rounds (`ar-20261214-95c2319cf5-r1` and `en-20261214-0ad7dd009e-r1`).

- **All remaining 2025 languages investigated & packs implemented (`ru1`, `ro1`, `es1`, `ar1`, `fr1` — joining `de`, `hu10`, `en1`):**
  - **Russian (`p8-ru1-7f3a987c06d7`):** 4,540 rows (2,111 unique = 53.5% repeats, 153 > 8,500 chars); `ru-RU.md`, `ru.language.txt`, `ru-RU.txt`, `ru.json`; covers `жид`/`жiд`/`яхуды`/`пейсатые`/`богоизбранные`/`лохокост`/`жидомасоны`/`жидобольшевизм` & war-rhetoric false-alarm guards.
  - **Romanian (`p8-ro1-606132574476`):** 1,844 non-empty rows (1,109 unique = 39.9% repeats; 990k trailing blank rows skipped by intake); `ro-RO.md`, `ro.language.txt`, `ro-RO.txt`, `ro.json`; grounded in BOND Romania / 2004 Wiesel Commission, covering Iron Guard/Antonescu/Codreanu/Sima, `jidan`/`ovrei`, and critical news/vandalism reporting false-alarm guards.
  - **Spanish (`p8-es1-a2aebfbf3aff`):** 722 non-empty rows (660 unique; 1.01M trailing blanks skipped); `es-INTL.md`, `es.language.txt`, `es-INTL.txt`, `es.json`; covers `jázaros`, `jud1o`/`jvdío`/`narizón`, `asesinos de Cristo`, `sayanim`/`Plan Kalergi`/`Plan Andinia`, AMIA 1994.
  - **Arabic (`p8-ar1-f0c47bc86018`):** 9,971 non-empty rows (5,756 unique = 42.3% repeats; `Primary Key` ID recognized; 999k trailing blanks skipped); `ar-MENA.md`, `ar.language.txt`, `ar-MENA.txt`, `ar.json`; covers MSA + dialects, verbatim Arabic quote rule, animal/emoji slurs, Khaybar chant, Holocaust denial, *Protocols*, Jews vs Israel distinction.
  - **French (`p8-fr1-c4e8e647f2a5`):** 83,852 rows (82,049 unique, 85% X/Twitter; `Item number` ID recognized); `fr-FR.md`, `fr.language.txt`, `fr-FR.txt`, `fr.json`; covers `dragons célestes` X code, `feuj` neutral vs slur guard, `youpin`, Dieudonné/`quenelle`, Vichy/Vel' d'Hiv, and heavy X/Twitter news/swastika-condemnation false-alarm guards.
  - Stratified 150-post sample workbooks built under `runs/dev/<lang>-sample-20261214/` for all 6 new languages (`en`, `ru`, `ro`, `es`, `ar`, `fr`); all stay `tested: false` / unreleased; updated `docs/LANGUAGES.md` and `checker/tests/test_checker.py`.

- **English (`en`) investigation & `en1` language pack implemented (`checker/languages/en.json`, `en.language.txt`, `checker/cultures/en-INTL.txt`, `docs/knowledge/locales/en-INTL.md`, `docs/LANGUAGES.md`):**
  - Inspected `spot_box/in/English_2025_Filtered_Sent to AI.xlsx`: 13,029 rows (0 empty, 9,966 unique = 23.5% repeats saved by reuse, 10.9% short <60 chars, 189 long >8,500 chars up to 10,003 all fitting `num_ctx=12288`), international Anglosphere social media (~98.9% English, ~1.1% non-English collector noise).
  - Created three-layer English pack `p8-en1-b009cfccf209` (`tested: false`, unreleased) covering English coded slang (`#6mwe`, `#271k`, `109countries`, `(((echo)))`, `small hats`, `the noticing`, leetspeak), conspiracy/religious myths (ZOG, Rothschilds/Soros, Great Replacement/Kalergi, Khazar, 9/11, Talmud distortion), and false-alarm guards (quoting/reporting antisemitism, blood libel, ADL, campus/policy debates).
  - Prepared deterministic stratified 150-post sample workbook in `runs/dev/en-sample-20261214/en_sample_150.xlsx` (ready to run on owner go-ahead; live Hungarian `hu10` undisturbed).

- **Hungarian held-out test figures populated without unlocking release (`checker/languages/hu.json`, `checker/client.py`, `checker/trust.py`):**
  - Added measured `hu10` held-out test figures (`client-hu-database-20261211`, 830 unseen sure posts, journal `149`) under `trust` with `measured_with` and `human_reference: true`, while keeping `tested: false`, `tested_with: null`, `released: []` so Hungarian stays unreleased.
  - `client.values` checks `trust["measured_with"]` (falling back to `tested_with`), replacing `"No test figures for this language, model and prompt version."` with real `Confidence Score`, `SPOT Test Support` (`strong`/`mixed`/`weak`), and `SPOT Test Evidence` on every assessed non-unsure row.
- **No actual model names in client evidence PDFs (`checker/evidence.py`, `checker/packages.py`):**
  - Removed the `"Model behind it"` column (`model` + `digest`) from both single-batch and merged `.evidence.pdf` files (naming AI roles & version numbers only: `The Judge v1`, `The Cleaner v1`, `The Shortener v1`, `The Healer v1`).
  - Redacted `model_and_prompt_are_the_tested_ones` check detail when unreleased and replaced `"Ollama ..."` with `"local runtime ..."` in the computer line.
  - Respected `trust.human_reference` in Section 7 so human-labelled references are not described as AI-made.
  - Rebuilt and verified `spot_box/check/client/hu_test-200_2026-12-14/` (`19/19` checks, `0` "No test figures", `0` model/runtime names in PDF); `389/389` tests pass.

## v0.6.11 (2026-12-14) — candidate copy-check fix, automated nightly backup, historical sources backfill & Linux CI

- **Candidate copied-instructions check fixed (`checker/prompt.py`, `checker/client.py`, `checker/packages.py`):**
  - `language_for_version` now resolves live, candidate, and historical note versions on disk.
  - `client.verify` and `packages._verify_merged_workbook` now check copied instructions against the round's/results' actual `prompt_version` instruction text (precomputing n-grams once per workbook instead of per cell), fixing false passes/misses on candidate tests.
- **Automated daily SQLite backup (`checker/ops/com.spot.daily-backup.plist.template`, `checker/ops/install-daily-backup.sh`):**
  - Installed user-domain LaunchAgent `com.spot.daily-backup` running `spot-backup -m checker --by ops backup --keep 14` daily at `00:45` (15 min before the 01:00 reboot) so `checker doctor`'s 48 h backup check stays green automatically.
- **Historical `sources` backfill (`checker/sources.py`, `checker/__main__.py`):**
  - Added idempotent `checker sources --backfill` and ran it on live (backfilled all 12 historical jobs including `Hungarian_2025_Filtered_Sent to AI.xlsx` and `sample_germany_full.xlsx` into **Intake → Recorded Sources**).
- **Linux CI compatibility (`4195d93`):** added `/proc/meminfo` fallback in `checker/guard.py` and `@unittest.skipUnless(sys.platform == "darwin")` on macOS `kern.boottime` test so `Runtime contracts` passes on `ubuntu-latest`.
- **GitHub Project #5 legacy triage (owner-approved):** labeled `superseded` and closed 75 pre-checker issues (`#1`–`#24` excl. `#12`–`#16`/`#19`, `#50`–`#57`, `#59`–`#60`, `#64`–`#111` excl. `#84`), moved 65 board cards to `Declined (NEVER)`, kept `#58` in `Roadmap (LATER)` and `#25`–`#49` open as future ideas (recorded in `docs/PROJECT_BOARD_MOVEMENT_LOG.md`).

## v0.6.10 (2026-12-14) — changes since commit `13d6b2e` (2026-11-30)

### 2026-12-14 — Release v0.6.10 cutover: `checker release`, §5 owner policies, German 12,288 alignment & GitHub tracking

- **Owner policy rules locked in code & docs (`docs/UI_REVIEW_ELEPHANT_GOLDFISH_2026-12-11.md` §5):**
  - Owner-only `promote` confirmed (no auto-promote).
  - Assistant-judged reference sets enforced as **practice-only** once any people-judged reference set exists for a language (`checker/loop.py::start_test`).
  - Added explicit owner command `checker --by owner release --language CODE --basis "..."` (`checker/training.py::release`, `checker/__main__.py`, wired into `checker/home.py::needs`) to atomically record a release entry in `checker/languages/<code>.json`, mark `tested: true`, and log a `release` journal entry.
  - German remains paused until Hungarian `hu10` completes.
  - Full verification suite passes: `bash script/verify-contracts.sh` (`224/224` checker + UI JSON contract tests and `160/160` legacy contract regressions = `384/384` tests pass).

- **Hungarian recovery rounds planned** (worker not interrupted):
  - `hu-20261210-6fc1ae76e1` (`hu_2025_pos01001-01500.xlsx`, round 5 early stop at 195/500 caused by 4 distinct posts sharing the same literary fable hitting the identical-explanation cap): planned `hu-20261210-6fc1ae76e1-r6` over the 305 pending rows (`--select rows`).
  - `hu-20261210-79b1993c29` (`hu_2025_pos02001-02500.xlsx`, round 5 1 failed row `row_no 262`, cut off at `num_predict=900`): planned fresh 1-row retry `hu-20261210-79b1993c29-r6`.
- **German `num_ctx=12288` alignment completed** (owner-approved; journal `171`; backup `runs/_archive/before-de-12288-20261214/de.json` and SQLite backup `checker-20261214-082313.sqlite3`):
  - Added released entry for `p8-9d82fdda60fd` at `"num_ctx": 12288` in `checker/languages/de.json` (preserving historical `8192` entries; `delivery_allowed` verified `True` for both `8192` and `12288`).
  - Retired all 125 open `8192` German rounds (`de-20261201-340bce9900-r4` .. `de-20261209-291f4f434e-r2` → `blocked`) and planned 125 `pending` `12288` rounds in exact file order (`de-20261201-340bce9900-r5` .. `de-20261209-291f4f434e-r3`, 62,024 pending rows, 0 `RoundMismatch`); German remains paused by owner. `222/222` tests pass.
- **Retired launchd plists archived and removed** (owner-approved): `com.spot.primary-service.plist`, `com.jev.decision-service.plist`, and `com.jev.retrain.plist` backed up to `runs/_archive/retired-launchagents-removed-20261214/` and removed from `~/Library/LaunchAgents/`. `checker doctor` now reports 12 of 13 checks OK (only intentional owner German pause remains).
- **UI roadmap tracked on GitHub Project #5 (`{spot} - From IDEA to LIVE`):** created Epic `#112` + 10 native sub-issues `#113`–`#122` covering Phases 0–6 (`Review (ALMOST)`) and `v0.6.10` release/owner-decisions cutover (`Todo (NEXT)`), logged in `docs/PROJECT_BOARD_MOVEMENT_LOG.md`.

### 2026-12-14 — UI review Phase 6: Sovereignty, provenance policy, backups, knowledge export, doctor & contract tests (owner: "please do it")

- Core (`checker/sovereignty.py`, new; `feedback.py`, `loop.py`, `training.py`, `appdata.py`, `__main__.py`;
  installed between rows, no pause; backup `runs/_archive/before-sovereignty-phase6-20261214/`; 214+ checker &
  JSON contract tests pass in `checker/tests/`):
  - **6.1 Reference provenance policy:** `feedback.provenance_of` classifies every reference set as `people` or
    `assistant`; `loop.decide` records `reference_provenance` in every structured decision; `training.promote`
    now refuses promoting on an assistant-judged reference set without explicit `--override` and `--reason`.
  - **6.2 `backup` & `export-knowledge`:** `backup` writes consistent online SQLite backups (`sqlite3.Connection.backup`)
    to `runs/checker/backups/` (keeping 14); `export-knowledge` exports prompts, language/country packs & notes,
    reference sets, training log, lessons, deliveries/sources metadata and `model_versions.json` into one dated
    `.zip` archive with a SHA-256 `MANIFEST.json` (**zero client post text**), verified via staging restore test.
  - **6.3 Extended `doctor` checks:** added *Model address is local only (loopback)*, *No retired launchd services
    installed* (reports `com.spot.primary-service.plist`, `com.jev.decision-service.plist`, `com.jev.retrain.plist`
    without removing anything), and *Recent database backup* (<= 48 h).
  - **6.4 Docs housekeeping:** added top-level `START_HERE.md`; archived retired `FOUNDATION.md` and `MONITORING_UI.md`
    into `docs/retired-0.5.2/` and replaced top-level copies with short pointers.
  - **6.5 Contract tests:** new `checker/tests/test_contracts.py` verifying every macOS screen's JSON payload keys
    against the Swift `Decodable` structs.
- App 0.6.10 (build 14, installed; 0.6.9 kept in `runs/_archive/`): Training shows *People-judged* vs
  *Assistant-judged* badges per reference set and explains provenance blocks on Promote; **Settings** now reads and
  saves the project checkout folder in `~/.config/spot/app.json` (moving the checkout no longer needs a rebuild) and
  adds *Save Database Backup* and *Export Knowledge Archive (.zip)* buttons.

### 2026-12-14 — UI review 5.7–5.8: Lessons as data, local `candidate draft` & filterable Training Log (owner: "please do")

- Core (`checker/lessons.py`, new; `model.py`, `store.py`, `loop.py`, `__main__.py`; installed between rows, no pause;
  backup `runs/_archive/before-training-5.7-5.8-20261214/`; 210 checker tests pass, 3 new):
  - **5.7 Lessons as data & local `candidate draft`:**
    - New `lessons` SQLite table and `lessons [--record --language L --reference R --from V1 --to V2]` command
      recording exact note-line diffs (`added_lines`/`removed_lines`) alongside shared practice error changes
      (`fixed_ids`, `regressed_ids`, `net_delta`, `verdict`: `helped`/`hurt`/`mixed`/`neutral`). Refuses opening
      held-out parts; hooked automatically into `loop.settle_test_plans` on practice tests.
    - `candidate draft LANG --reference NAME` asks `{spot}`'s own loopback-only local model (`OllamaModel.suggest_json`)
      to propose up to 4 meaning-and-context note edits from practice error summaries and past lessons — zero external
      services, zero raw post text in prompts, never edits files or promotes automatically.
  - **5.8 Filterable `journal`:** `Store.journal` and CLI `journal` now filter by `--kind`, `--language`, `--version`
    (exact or prefix), `--by-actor`, and `--search` (summary substring), with `--with-facets` returning distinct
    filter values and total count for the UI.
- App 0.6.9 (build 13, installed; 0.6.8 kept in `runs/_archive/`): Training page adds **Suggest Lines (Local AI)**
  in the candidate editor (cards badged as local suggestions with *Append to Draft* — never auto-saved), a **Lessons
  learned** panel in *Candidate & Loop*, and a dedicated 3rd tab **Training Log** with Kind / Language / Version /
  By / Search / Limit filters and expandable formatted JSON details per entry.

### 2026-12-14 — UI review Phase 3: Sources preview, provenance register, auto-split intake & Languages page (owner: "please do")

- Core (`checker/sources.py`, new; `store.py`, `__main__.py`; installed between rows, no pause; backup
  `runs/_archive/before-sources-phase3-20261214/`; 207 checker tests pass, 4 new):
  - **3.1 `inspect FILE`:** previews any `.xlsx` before intake — detected columns, rows with/without category,
    unrecognised flags, duplicate post count, zero-dependency language guess (script + stopwords/diacritics),
    auto-split plan, and time estimate based on unique texts. Verified on `Hungarian_2025_Filtered_Sent to AI.xlsx`:
    reports *"No category column: {spot} gives its own category, nothing to agree or dispute."*, Hungarian (`high`
    confidence), 26 groups of 500 (~22.6 h), zero post text in output.
  - **3.2 `sources` table (`sources` command):** stores sender, country, purpose, kind (`client`/`reference`/`training`/
    `sample`), SHA-256 fingerprint, row counts, and linked job ID. `add`, `submit`, `split`, and `ingest` all record it.
  - **3.3 `ingest FILE`:** validates, records source provenance, and queues small sheets (`<=500` rows) in `box/in/`
    or automatically splits large sheets (`>500` rows, `with-category` first then `without-category`) into 500-row
    backlog groups registered as one job.
  - **3.4 `languages`:** returns every pack's live version, active candidate, version history (`hu2 -> hu6 -> hu8 -> hu10`
    with dates, actors, reasons, rollback readiness), noise, release basis, and work/asset counts.
- App 0.6.8 (build 12, installed; 0.6.7 kept in `runs/_archive/`): **Intake** upgraded with the *Add Source* preview
  workflow (choose file → inspect preview → kind, language, country, sender, purpose → confirm/auto-split) plus a
  *Recorded sources* list; new **Languages** page (`⌘⇧9`) displaying every pack's live version, candidate, release
  basis, noise, and full version history with a direct *Open in Training* shortcut.

### 2026-12-14 — UI review Phase 4: Outputs, package builder, deliveries register & version/category filters (owner: "go for it")

- Core (`checker/packages.py`, new; `store.py`, `appdata.py`, `home.py`, `__main__.py`; installed between rows, no
  pause; backup `runs/_archive/before-outputs-phase4-20261214/`; 203 checker tests pass, 3 new):
  - **4.1 & 4.3 Package builder (`package`):** `package JOB --rows 1-500|all --kind delivery|experts-check` builds a
    verified client folder under `box/client/` containing the client `.xlsx` (single-batch fast path uses `client.build`
    + 19 checks; multi-batch/sliced ranges merge with the sender's formatting and pass the same verification rules),
    `.evidence.pdf` with exact SHA-256 fingerprint, covering letter (`.docx` via stdlib zipfile), and for `experts-check`
    the blind 3-tab experts' review workbook (imports straight back into `feedback import`). Unreleased languages are
    refused for `delivery` and allowed for `experts-check`, clearly marked *"held, not released"*.
  - **4.2 Deliveries register (`deliveries`, `sent`):** new `deliveries` table in SQLite tracking package ID, job,
    language, kind, version, rows, files with SHA-256 fingerprints, built/sent timestamps, recipient and notes; `sent`
    marks a package sent and logs `delivery_sent` in the training log. Unsent new packages surface in **Needs you**.
    Backfilled all 5 existing `box/client/` packages (`hu_first-500_2026-12-11` marked sent 2026-12-11 from journal 73;
    the other 4 await owner confirmation).
  - **4.4 Version & category filters (`rows`, `report`):** `--version` (exact or short prefix, e.g. `p8-hu10`) and
    `--category` filters added to `appdata.rows_page` and `appdata.job_report`, returning `version_options` and
    `category_options`.
- App 0.6.7 (build 11, installed; 0.6.6 kept in `runs/_archive/`): new **Outputs** page (per-job delivered/held/package
  overview, one-click *Build Package* form, *Deliveries register* with SHA-256 files, *Open Folder* and *Mark as Sent…*);
  **Reports** and **Review** now have Version and SPOT-category pickers, and Reports category rows link straight into
  filtered Review.

### 2026-12-14 — UI review 5.3–5.6: the training loop as buttons (owner: "go this way")

- Core (`checker/loop.py`, new; `training.py`, `service.py`, `home.py`, `snapshot.py`, `__main__.py`; installed between
  rows, no pause; backup `runs/_archive/before-training-loop-5.3-5.6-20261214/`; 200 checker tests pass, 5 new):
  - **5.3 Pass marks as data & `decide`:** `noise LANG CHANGED TOTAL` stores measured per-language run-to-run noise
    in the training log (Hungarian 6 of 250 recorded); `marks` logs structured pass-mark rules before results;
    `decide` evaluates every rule against candidate and multi-round baseline scores, enforces the held-out-seen
    rule, and logs a structured `decision`. Verified read-only (`--dry-run`) on live DB against `hu6` (`claude-hu-20261210d`):
    all 7 marks pass and match journal 69 exactly (`78 vs 77`, `1 vs 3`, `0 vs 1`, `14 vs 20 <= 16`, `1 vs 6 <= 7`, `8.0 s`, `0 failed`).
  - **5.4 Candidate authoring & versioning:** `candidate show/new/edit/drop` creates versioned note files (`hu11`, etc.),
    computes diffs against live, refuses editing live note files or editing while a test round is open, and logs every
    change (`candidate`, `candidate_edit`, `candidate_drop`) without hand-editing `hu.json`.
  - **5.5 One-click `test` & auto-decide:** `test LANG --reference NAME` builds a test sheet in `data_dir/training_tests/`
    from stored rows, refuses already-seen held-out sets, logs noise-aware pass marks first, and queues candidate +
    fresh live held-out baseline rounds. `Service._export_completed` (and `candidate show --settle`) auto-scores and
    runs `decide` (`by="system"`) once test rounds finish; **Needs you** surfaces passed/failed candidates directly.
  - **5.6 Gated `promote` & `rollback`:** `promote` now requires a passing structured decision for the candidate's exact
    version unless `--override` is passed with a reason; `rollback LANG --reason "..." [--to VERSION] [--rejudge-done]`
    restores a previous version from append-only `history`, retires/re-plans unfinished rounds and optionally re-judges
    finished split-job groups in file order (tested in staging unit tests).
  - The running 24/7 worker loads the `Service` auto-decide hook at its next restart (01:00); until then `candidate show --settle`
    and the app's *Check / Settle Decision* button settle finished plans on demand.
- App 0.6.6 (build 10, installed; 0.6.5 kept in `runs/_archive/`): Training page now has **Candidate & Loop** (language
  & noise bar, branch/drop candidate, note editor with live unified diff, one-click Test Candidate, live test progress
  and per-mark pass/fail breakdown, owner-only Promote / Override and version-history Roll Back with confirmation
  dialogs) alongside **Answers & Errors** (5.1–5.2 preserved).

### 2026-12-13 — Hungarian hu10 live, model context 12,288 (owner: "check the warning and errors", "Test larger context", "Yes, at promotion")

- All judging had stopped on 12-12 01:23 (safeguard: two groups in a row stopped early). Cause (journal 137): hu8's
  titles-and-fragments line made every short post "Not Antisemitic but unsure"; later groups hold more short posts
  (13% → 40%), unsure answers rose to 25-32% and passed the 30% limit. The same line was copied word for word into 2
  explanations (group 8's client file failed "No internal instructions or file paths"). The client's database has no
  unsure labels.
- hu10 = hu8 with that one line changed: words that claim nothing are Not Antisemitic and sure; unsure only when the
  words point toward Jews, Israel or a hidden power and the missing part could decide (`runs/dev/hu10-fragments-20261213/`;
  journal 138). Marks first (journal 139), then test rounds: held-out 79.0% (same as hu8), false alarms 12.5%, unsure
  34 of 830 (hu8 101) and 4.2% on group 9 (hu8 32%), no copied instructions, 7.5-7.7 s. Promoted with `--rejudge-done`
  (journal 150): all 26 Hungarian groups judged again with `p8-hu10-fcbc2909cced`. Not released.
- Long posts: with the Hungarian notes the fixed instructions take about 4,400 tokens, so posts over about 8,500
  characters failed 3 times as "post too long for the model context" (12 rows; 91 distinct long texts in the job).
  Test at 12,288 (journal 146, worker paused 17:00-17:16): 13 of 13 long posts fit, 12 answered, 3 normal posts gave
  word-for-word the same answer as at 8,192, model memory 18-21 GB (22-23 GB before), swap fell; a long post takes
  21-60 s. `checker/config.py` `num_ctx` 8192 → 12288 at the promotion (live and staging; worker restarted 20:05;
  backup `runs/_archive/before-hu10-promote-20261213/`; 195 tests pass).
- Found, not fixed: the client file's copy check compares with the live version's instructions, so a candidate's test
  round is checked against the wrong text. `run-next` given before the worker's 01:00 restart on 12-11 waited for the
  restart (the worker then ran older code).

### 2026-12-11, night — Hungarian hu8 live (promoted), still not released; 200-row client test queued (owner's "Train hu7 first" and "change to 200 rows")

- Work files: `runs/dev/hu7-train-20261211/` (notes hu7–hu9, practice and held-out sheets, `compare_heldout.py`,
  `heldout_compare.json`). Notes files copied into `checker/languages/` and `checker/cultures/` in live and staging.
- The client's database has two kinds of rows ("Processed By"): Istvan_User and Nora_User (3,742 rows, 43.7%
  antisemitic) and Abel_User (909) plus unnamed rows (840, IDs 11,869–12,739), all antisemitic. Agreement is much
  lower on the second kind (journal 114).
- hu7 (Wass allegory, hidden power, vermin, titles, Israel, coded meanings): 74.8% on 400 practice posts, false
  alarms up; not tested further (journal 108, 111, 114). hu8 narrows hidden power to Jews, widens the Israel line
  and adds the "metélt" slur: 79.0% on practice, false alarms 19 (hu6 74.5%, 24; journal 117, 121). hu9 adds the
  client's answers to the questions (`spot_box/check/client/hu_answers-to-questions_2026-12-11/`; journal 118):
  78.2% on practice, so hu8 went to the held-out test (journal 124, 128); hu9 is kept for the next candidate.
- Held-out test of hu8 (837 posts, marks of journal 125 set before): agreement 79.0% (656 of 830), misses 28.4%,
  false alarms 12.0%, 7.8 s per row. On the 579 posts hu6 also answered: hu8 79.1%, hu6 75.3% (+3.8 points; hu8
  right alone on 35, hu6 on 13). Istvan/Nora rows 84.5%. Promote marks passed, release marks missed (journal 132).
- `promote hu --rejudge-done` (backup `runs/_archive/before-hu8-promote-20261211/`, pack and database): live
  Hungarian is `p8-hu8-dee6a224c5a3`; 11 unfinished rounds planned again and 15 finished groups judged again, in
  file order (about 29 h). Pack live = staging; 195 tests pass in live. Hungarian is not released.
- The 200-row client test (owner: 200 rows, not 500): `runs/dev/hu-client-test-200-20261211/` (`build_sheet.py`:
  200 random posts not in the client's database, not in any earlier test sheet, ID above 500, original formatting
  kept; `build_review.py`; `build_letter.py`, English and Hungarian). Batch `hu-20261211-b7cd4efc6b`, a normal round
  judged by hu8, put first with `run-next`.

### 2026-12-11, evening — Hungarian scored against the client's categorized database: not released (owner's "Score, then release")

- The client's database (`Hungarian_2025_Categorized.xlsx`, 5,493 posts of the 2025 Hungarian file categorized by
  the client's team) is kept in `spot_box/check/client/hu_categorized-database_2026-12-11/` (sha256 249766f8…) and
  stored as reference set `client-hu-database-20261211` by client (practice 4,435, held out 1,058; journal 90).
- Pass marks set before the score (journal 89). hu6 on the 15 finished groups (3,509 posts): agreement 77.7% (mark
  85%), misses 28.8% (mark 15%), false alarms 11.7% (pass), 7.8 s per row (pass). Not released (journal 106).
- Error pattern, practice part only (journal 107): demonizing Israel counted as Anti-Israel by the client;
  hidden-power codes and the Wass "Rats' conquest" allegory counted as antisemitic by the client, against lines
  of the hu6 country notes; fragments the client's people judged with more context, where hu6 is wrongly sure.
  The hu4–hu6 lines were written from Claude's own reference sets; the client's people judge these codes the other
  way. Next: hu7 from the client's practice part, tested on its held-out part.

### 2026-12-11, evening — the client changes the Hungarian reference (client feedback relayed by the owner)

- The client's experts will not categorize the 500-row pilot (journal 73). The client sent a categorized Hungarian
  database to use instead, offers one for Romanian too, and wants the large-volume work to start as soon as
  possible; spot checks and answers to the questions stay a priority. Logged as journal 87 (kind
  `client_feedback`). The database is not on this Mac yet.
- Needs you follows the client's newest logged word on a language (`client_feedback` with title, next step and
  level) instead of the package it answers (`checker/home.py`; backup `runs/_archive/before-client-word-20261211/`;
  journal 86; 195 tests pass in live).

### 2026-12-11, late afternoon — UI review Phase 2: the owner's order (owner's "Phase 2 next")

- Core (`checker/order.py`, new; `store.py`, `service.py`, `engine.py`, `snapshot.py`, `home.py`, `__main__.py`;
  installed between rows, no pause; backup `runs/_archive/before-order-phase2-20261211/`; journal 84; 194 tests pass
  in live):
  - `priority JOB N`, `run-next JOB`, `pause --job` / `resume --job`, `share de=2 hu=1` / `share --clear`. Kept in
    `<data>/ORDER.json`; every change is a training-log entry of kind `order`. An unreadable file holds every job and
    shows in Needs you.
  - `Store.pick_round` keeps the fixed rules first (test rounds, then a started round), then the highest job
    priority, then languages take turns. With a share of n a language counts from its n-th latest start, so it gets
    n groups for one of a language with share 1. Without priorities or a share the order is exactly as before
    (tested).
  - A paused job's round stops after the row in progress (like a paused language) and goes on where it stopped.
  - `queue` and the snapshot list the jobs in the worker's order with when each is done.
  - The heartbeat says whether the worker follows the order. The worker now running (pid 722) was started before
    this and follows it from its 01:00 restart; until then order changes are shown but not followed.
  - Deviation from the plan: `pause --job` / `resume --job` instead of `hold JOB` ("held" already means a group
    kept back for release or a fault). Up / Down change the priority by one.
- App 0.6.5 (build 9, installed; 0.6.4 kept in `runs/_archive/`; source backup
  `runs/_archive/before-order-phase2-app-20261211/`; journal 85): a Queue page with the jobs in order, when each is
  done, Run next / Up / Down / Normal / Pause-Resume per job (Pause and Resume ask first), turns per language, and
  the next groups; "Change the order…" on the Dashboard's Next panel. Checked on screen; no order was set in live.

### 2026-12-11, afternoon — UI review Phase 1: the goldfish home, Now / Next / Needs you (owner's "Phase 1 next")

- Core (`checker/home.py`, new; `store.py`, `snapshot.py`, `__main__.py`; installed between rows, no pause; backup
  `runs/_archive/before-home-phase1-20261211/`; journal 82; 185 tests pass in live):
  - `next_round` now shares its choice (`Store.pick_round`) with `upcoming_rounds`, which plays it forward. A test
    runs the worker and checks that it takes the rounds in the previewed order. The worker loads this at 01:00;
    its behaviour is unchanged (the turn-taking tests pass as before).
  - `queue`: the round in work first, then the next rounds with rows left and rough times; a paused language's
    work apart (German: 125 rounds, 61,692 rows).
  - `needs`: what only the owner can do, each with one action. Today: 2 Hungarian rows could not be judged (group
    6,501–7,000); German is paused (Resume German); Hungarian waits for the experts' categories (Open Training).
    Groups of samples and training jobs ask nothing (their holds are expected); a sample group whose round was
    stopped on 30 Nov is no longer reported as a fault.
  - Both are in the snapshot. A fault in them shows as a need instead of breaking the app's poll.
  - Each language in the snapshot says whether its live version is released, and on what basis.
- App 0.6.4 (build 8, installed; 0.6.3 kept in `runs/_archive/`; source backup
  `runs/_archive/before-home-phase1-app-20261211/`; journal 83): the Dashboard opens with Now (job, language,
  version, group, rows, time left), Next (next five groups with start times; a paused language's waiting work) and
  Needs you (each item with its button), then a line per language with Pause/Resume that asks first. Checked on
  screen; the Pause question was cancelled, nothing changed.

### 2026-12-11, midday — UI review 5.1–5.2: expert answers in, errors out (owner's "Yes, start 5.1–5.2")

- Core (`checker/feedback.py`, new; `__main__.py`, `training.py`; installed between rows, no pause; backup
  `runs/_archive/before-feedback-errors-20261211/`; journal 80; 178 tests pass in live):
  - `feedback import FILE --job JOB`: reads the experts' sheet sent on 12-11 as it comes back (tab
    "1 Your categories": ID, YOUR CATEGORY, IHRA example, note; tab 2's "Your view of SPOT's answer" goes into the
    note), or any sheet with an ID and a category column (never "Assigned"/"SPOT" columns). Refuses, by ID, unknown
    IDs, repeated IDs and unknown categories; "Cannot decide" is stored as not sure; blank rows are counted, not
    stored. Stores a reference set by `client-experts`, never changed, with a copy of the file (never overwritten)
    and its fingerprint. `--check` stores nothing.
  - The set is split by itself: 20% of each category held out (lowest sha256 of name and ID), and posts an earlier
    set already used as practice stay practice (18 of the pilot's posts were in Claude's practice sets).
  - `errors [VERSION] --reference NAME`: false alarms, misses and wrong categories with {spot}'s reason and quote
    and the reference category and note; "agrees" means the same answer to antisemitic-or-not, as in `score`.
  - The held-out rule is kept by code: opening a held-out part logs `looked_at`; `score` then reports it as
    `held_out_seen`. A held-out part that a later set mostly (half or more) trains on counts as looked at
    (`claude-hu-20261210`, `b` and `c` show as seen; `d` is still unseen).
  - `references` lists the sets.
  - Checked on a copy of live: a filled copy of the sent sheet (categories made up for the test) imported without
    editing: 480 posts, practice 387, held out 93, 20 blank, 33 cannot decide. Against live with `--check`: same
    figures, nothing stored. The test copy was deleted.
- App 0.6.3 (build 7, installed; 0.6.2 kept in `runs/_archive/`; journal 81): new Training page. Import expert
  answers (check, then Store), reference sets with their held-out status, and an error browser (version, part,
  kind; post, {spot}'s answer and theirs side by side). Opening a held-out part asks first. Checked on screen with
  hu6 against `claude-hu-20261210d` practice: 13 false alarms, 1 miss, 3 wrong categories, as in the log.

### 2026-12-11, late morning — Phase 0 of the UI review: the screens tell the truth (owner's "Yes, start Phase 0")

- Core (installed between rows, no pause; backup `runs/_archive/before-phase0-truth-20261211/`; journal 74, 78):
  - `snapshot`: the round in work is the worker's own (heartbeat), else the round it takes next; a paused
    language's round is not named. Rows left in that round and in all planned rounds are separate figures.
  - A group delivered once stays delivered while a newer round on it waits (German: 119 groups, was 0).
  - Jobs carry rows per instruction version (live and older), the real work left (re-judging included, used for
    the ETA), one "not sure" figure for jobs with and without the sender's categories, and held reasons in plain
    words once per job. A hold that waits for the owner's release is "held for release", not "attention".
  - Alarms that closed by themselves (the 01:00 restart's model gap) are not shown.
  - Expected holds are logged as info, without a notification, from the next restart (`service.py`).
  - Job kinds: client, training, sample. A job whose only rounds are test rounds is training; `kind` sets it
    (logged). hu_sample_150 set to training, the two German pilots to sample (journal 75–77).
  - "Another round over unsure rows" also takes rows SPOT doubts where the sender gave no category.
  - 8 new tests; 171 pass in live.
- App 0.6.2 (build 6, installed; 0.6.1 kept in `runs/_archive/`; source backup
  `runs/_archive/before-phase0-app-20261211/`; journal 79): badge and Run State show the group in work with
  its version; cards say "held until Hungarian is released (expected)" without orange; no dispute figures for a
  job without the sender's categories; client work listed apart from training and samples; Review, Reports and
  Operations load by themselves and say "Loading" instead of "No rows"; Reports shows the live version and plain
  reasons per file; Intake starts on a running language; round choices fit the job. All six pages checked on
  screen. The 24/7 worker was not paused or restarted.

### 2026-12-11, morning — UI review (Elephant-Goldfish model) and implementation plan (owner's request)

- The owner sent the Hungarian first-500 package to the client for the first human test (journal 73).
- `docs/UI_REVIEW_ELEPHANT_GOLDFISH_2026-12-11.md`: review of the app (0.6.1) and the core for choosing what
  runs, order, sources, outputs and training back, plus sovereignty. Ten bottlenecks; plan in phases 0–6 (truth
  fixes first, then expert answers in and errors out); four decisions for the owner. Nothing in live changed.

### 2026-12-11, night — Hungarian: hu5 failed by one, hu6 passed and is live; retired rounds stop

- hu4 failed pass mark 4 (practice 14 errors, at most 9). hu5 (hu4 plus the insult-name line again, "holokamu",
  a kind-mention line and the author's own Gaza-genocide claim) failed mark 4 by one: 14 errors, at most 13. It
  fixed all 5 of hu2's practice misses but added false alarms where it lacked a meaning. hu2 stayed live both
  times.
- hu6 = hu5 plus five meanings, from practice errors only: shop and brand names are not insults; "náci/náczy" mean
  Nazi; condemning Arrow Cross or SS hero-worship opposes antisemitism; praise of Jews is not a stereotype;
  Albert Wass readers are not antisemitic by that alone. Reference `claude-hu-20261210d`: the 450 posts judged
  before as practice, plus 100 new posts judged blind as held out. Pass marks logged first (journal 57).
- hu6 passed all six marks (journal 69). Held out, 83 sure posts: agrees on 78 (hu2 77), misses 1 (hu2 3), wrong
  category 0 (hu2 1). Practice, 367 sure posts: 14 errors (hu2 20). 8.0 s per row. Promoted 00:08 with
  `--rejudge-done`: `p8-hu6-2b19840c6a67` is live for Hungarian. Groups 1–3 are judged again first, then
  groups 4–26.
- Fix: a round that promote retires while the worker is running it now stops after the row in progress and stays
  `blocked`. Before, the worker went on and would have marked it complete. Found at this promotion (group 4, hu2,
  420 of 500 rows). The worker was restarted once at 00:09 to stop it. New test; 164 tests OK; backup
  `runs/_archive/before-retired-round-stop-20261211`.
- Hungarian first 500 for the client's experts, rebuilt from hu6's group 1 (round `hu-20261210-f47e7499b1-r3`, 172
  antisemitic): `spot_box/check/client/hu_first-500_2026-12-11/`. File, evidence record, experts' sheet and the
  letter with the owner's final text; only the date, the file names (now as the letter names them) and the figures
  of our own check changed (550 judged, 450 used for the notes, 78 of 83 sure held-out posts agreed). Checked
  against the original sheet. The hu2 package is in `superseded/hu_first-500_2026-12-10_from-hu2/`. Not sent.

### 2026-12-10, night — Hungarian training, round 2: hu4 tested in live (owner's request)

- Noise measured: hu2 run twice on the same 250 posts (a copy run and the live test round) changes
  antisemitic-or-not on 6 posts. Pass marks now allow for it.
- hu4 written from hu3's practice errors only: most were stance errors (words the author quotes, reports or
  condemns read as the author's own). hu4 drops hu3's insult-name line, sharpens the Jesus and invented-meaning
  lines, and ends with one check, "whose words are they?". Candidate `p8-hu4-7d0ea9478e1f`; hu2 stays live.
- New reference set `claude-hu-20261210b`: the first 250 posts as practice, 100 new posts judged blind as held
  out (the first held-out set was looked at, so it became practice).
- Pass marks logged before any result; test rounds in live: hu4 on all 350, hu2 fresh on the 100 new posts.
- `promote --rejudge-done`: the finished groups of the language's jobs are judged again with the new version, in
  file order, group 1 first. Test fix: `training.py` reads the package path when it runs. 163 tests OK; installed
  without a restart (the worker does not use this code); backup `runs/_archive/before-rejudge-done-20261210`.

### 2026-12-10, evening — Hungarian first 500 for the client's experts (prepared, not sent)

- `spot_box/check/client/hu_first-500_2026-12-10/`: rows 1–500 of the Hungarian file (ID 1–500) as judged in live
  with hu2 (167 antisemitic), its evidence record ("held, not released"), a sheet for the client's experts (tab 1
  their own category without {spot}'s answers, tab 2 {spot}'s answers for their view) and a letter in English and
  Hungarian: the pilot, the request for expert categories, eight questions on Hungarian posts and the two open
  questions of the earlier draft, which moved to `superseded/`. Builders: `runs/dev/hu-pilot-500-20261210/`. The
  owner sends it. The owner kept both passages that were highlighted for confirmation (our own check with an AI
  assistant; the two German decisions); the final letter has no highlights, the highlighted copy is in
  `superseded/`.

### 2026-12-10, late afternoon — one live system; training log; training runs in live (owner's request)

- The owner: "this system should log everything we do with it. when we train, how we train" and "we have one
  system, the live that we train". Training no longer runs in copies.
- Training log: an append-only `journal` table in the live database. The system logs each version the first time it
  is used (with a fingerprint of each layer), each finished test round, each pause and resume (also by the
  safeguard), each queue and promotion; people add pass marks, decisions and findings with `note`; everyone is
  named (`--by owner|claude`). `journal` lists it; the app shows the latest 30 entries in a new "Training log" panel
  on the dashboard (app 0.6.1; 0.6.0 kept in `runs/_archive/`).
- Training in live: reference sets (someone's own judgement of posts, practice and held-out, never changed),
  a `candidate` version in the language pack, test rounds (`add --test`, `round --candidate`) that go before
  normal work and are never delivered (held, check `not_a_training_test`), `score`, `promote`. Method:
  `docs/TRAINING.md`. Normal rounds keep exactly their checks and report layout.
- Installed 15:51 (backup `runs/_archive/before-live-training-20261210/`, code and database); 161 checker tests pass
  (10 new). Today's training was written into the log at the times it happened, marked backfilled.
- Hungarian hu3 is the candidate (`hu.language.hu3.txt`, `hu-HU.hu3.txt`, `p8-hu3-e204e2a58a29`). Claude's 250
  judged posts are stored as reference set `claude-hu-20261210`. Test rounds over the 250 posts with hu2 (live) and
  hu3 run in live since 15:52; the Hungarian run continues after them where it stopped.
- Result (17:02, logged): hu3 held-out 84/87 agree (hu2 83/87), false alarms 3 (3), misses 0 (1), category 23/24,
  8.1 s; practice 122/129 (hu2 120/129). Pass mark 4 missed: 3 of hu2's 9 practice errors fixed, 5 needed (1 new).
  hu2 stays live; hu3 stays the candidate. The live hu2 baseline differs from the copy's (practice false alarms 7
  against 5).
- Fix, 19:09: a round that made way for a test round now continues right after it. Before, it waited until every
  newer round was done: Hungarian group 1 (97 of 500 rows) waited from 15:52 while groups 2 and 3 finished and 4
  started. 162 tests pass (1 new); backup `runs/_archive/before-made-way-fix-20261210/`.

### 2026-12-10, afternoon — Hungarian notes hu2 after the sample

- The 150-post Hungarian sample (H4) finished at 14:45: 8.2 s mean, 7.2 s median, 0 failures, 46 antisemitic
  calls, reasons in English. In a few posts the model made up the meaning of words it did not know (a nickname or
  an abbreviation read as a slur or as code for Jews, "Gázába" ("to Gaza") read as gas) and called them antisemitic.
- Hungarian paused at 14:46. Two lines added to the Hungarian language notes (`hu.language.txt`, label hu2): never
  invent the meaning of an unknown word, nickname, abbreviation or emoji, and be unsure instead; Hungarian endings on
  place names. Checked on 39 sample posts: the 20 clear antisemitic posts stay antisemitic, the 9 clean ones stay
  clean, and 2 of the 4 invented readings drop out (`runs/dev/hu2-check-20261210/result.txt`); 9.3 s mean.
- Installed at 14:56 (backup `runs/_archive/before-hu2-notes-20261210-2/`; one test had the old label fixed in it,
  so the first try put the old files back by itself). The 26 unfinished hu1 rounds are retired as blocked (8 rows
  done; their results are kept), the count of bad batches is restarted, and 26 hu2 rounds are planned in file order.
  German stays p8-9d82fdda60fd; Hungarian is p8-hu2-539b801940d0, still held until released.

### 2026-12-10, afternoon — German paused; all Hungarian rows judged (owner's request)

- New: pause one language (`pause --language de`, `resume --language de`). Its rounds wait while other
  languages go on; its started round stops after the row in progress and continues where it stopped. The pause is
  a file (`runs/checker/PAUSED_LANGUAGES.json`), so restarts keep it; `status` and `doctor` show it.
- German paused at 14:23: the re-judge round `de-20261201-340bce9900-r4` stopped at 332 of 500 rows; 124 German
  groups wait. Nothing is lost.
- The Hungarian file is cut into 26 groups of 500 (`backlog/hu/hu_2025_pos…`, 12,739 rows) and queued after the
  150-post sample. Hungarian is not yet checked, so each group is held, not delivered, until the owner releases it.
- Installed 14:23; backup `runs/_archive/before-language-pause-20261210/`; 151 checker tests pass (4 new).

### 2026-12-10, afternoon — languages as parallel projects; Hungarian started (owner's yes)

- The Judge's instructions are put together from layers: the shared core (`prompts/base.txt`, named `p8`),
  then a language's own notes and its country's notes (`languages/<code>.language.txt`, `cultures/<locale>.txt`).
  Each pack pins the core it was checked with; version labels show the layers (`p8-hu1-…`). German has no notes
  and keeps `p8-9d82fdda60fd`.
- Languages take turns on the model: a started round is finished first, then the language that has waited
  longest goes next. With one language nothing changes.
- The intake reads an ID column named "Primary Key" (the Arabic file).
- Hungarian pack (`tested: false`), with language notes (178 words) and Hungary notes (298 words); a sample of
  150 Hungarian posts is queued in live (results held until Hungarian is checked and released).
- Installed 14:04 while the German re-judge ran (its round continued); backup
  `runs/_archive/before-language-layers-20261210/`; 147 checker tests pass (8 new).
- New: `docs/LANGUAGES.md` (status board), `docs/knowledge/` (decisions register, lessons, Hungary background);
  the request to the client for the Hungarian reference (not sent).

### 2026-12-10, afternoon — p8 released into live; all German rows judged again (owner's yes)

- Live {spot} judges with p8 (`p8-9d82fdda60fd`) since 13:36, released by the owner with two pass marks
  missed (see the plan, section 8). The language pack records it under `released` with that basis; `doctor`
  reports "tested or released by the owner". Backup: `runs/_archive/before-p8-release-20261210/` (code and
  database). 139 checker tests pass.
- New rounds over every row of all 125 German groups (62,024 rows), groups with the client's category first
  (`runs/dev/judge-instructions-p8-20261210/queue_all.log`). About 6 days at 8–9 s per row. Each group is
  checked and delivered with its evidence record as usual.

### 2026-12-10, afternoon — p8 written and checked (not released)

- p8 (`p8-9d82fdda60fd`) in `runs/dev/judge-instructions-p8-20261210/`: the client's 3D test, the owner's
  decisions D1 (own genocide accusation = demonization) and D2 (boycott of Israel = double standard), and every
  claim about Israel counted even when the post mainly attacks someone else (item 2397).
- Checked on 120 posts: 5 of 7 pass marks met; 22 of 40 sampled misses moved (mark 25) and 1 of 20 agreed posts
  lost (mark 0). A second draft did worse and was dropped. Live {spot} still judges with p7.

### 2026-12-10, noon — {spot} runs unattended again (plan step 0, owner's yes "Yes, start")

- Held groups no longer pause the worker: only two groups in a row that stopped early or were blocked do. Before,
  one stopped group plus one held group paused {spot} from 4 to 7 December.
- The client-file check for model names looks for real model names only (a family with its version or size tag,
  a size tag after a name, the model servers, a digest). Ordinary words in an explanation ("Gemma", "granite",
  "§ 261b", "35B") held four groups by mistake.
- The category-shift check compares a group only with accepted groups of the same kind **and the same
  instruction version**, so a new version is not held for changing categories, as it is meant to.
- Early checks while a round runs start after 50 rows and need at least 8 cases (before: 20 rows, 3 cases; five
  copies of one campaign post stopped a group).
- Installed 12:50 while idle; backup `runs/_archive/before-unattended-fixes-20261210/` (code and database);
  139 checker tests pass; worker restarted gracefully.
- The four falsely held groups were checked again: `de_nocategory_pos14501-15000` and
  `de_nocategory_pos18501-19000` delivered (19 of 19 client-file checks). `de_flagged_pos27001-27500` and
  `de_flagged_pos30501-31000` are still held, now for a real category shift against the newest accepted group
  (−28% and −23% Not Antisemitic); they are judged again with p8 in step 4. Old held copies:
  `runs/_archive/held-before-model-name-fix-20261210/`.

### 2026-12-03, evening — p7 released into live (owner's request)

- Live {spot} judges with p7 (`p7-e1b05efc8b6f`) since 16:38. The language pack records it under `released`
  (owner, date, basis): it passes the delivery check, and its rows say that no test figures exist instead of
  showing p4's. The evidence record quotes the release basis; `doctor` reports "tested or released by the owner".
- The next 500 were judged again in live (round 2) and delivered with every check passed; the client copy is
  `spot_box/check/client/de_next-500_2026-12-03/`. 136 checker tests pass.

### 2026-12-03, late afternoon — next 500 judged again with p7; client package rebuilt

- p7 (`p7-e1b05efc8b6f`) judged items 2380–4568 in a separate copy while live {spot} was paused (owner's yes,
  15:04–16:20). Fewer false alarms than p5 (18 against 31; p4 38), a few more Anti-Israel agreements (64; p4 58),
  about 9.1 s per row. Live {spot} still uses p4. Results: `runs/dev/next500-p7-20261203/`.
- The client package now holds the p7 file, its evidence record, a new next-500 decision sheet and a letter with
  the p7 figures; the p5 versions moved to `superseded-p5-20261203/`. Not sent.

### 2026-12-03, afternoon — next 500 judged with the new instructions for the client's quality check

- p5 (`p5-82e5a381fe5d`) judged items 2380–4568 in a separate copy while live {spot} was paused (owner's yes,
  11:40–13:04). Live {spot} still uses p4. Results and comparison: `runs/dev/next500-p5-20261203/`.
- Client package with the letter, two decision sheets, the p5 file and its evidence record, zipped for sending.
- New `docs/REFERENCE_SOURCES.md`; labelling rules in `docs/GOLD_SET_PROTOCOL_HU.md` follow the IHRA examples.

### 2026-12-03 — two false stops fixed (installed 11:32 with the owner's yes)

- Client-file check: a cell counts as leaked instructions only when it repeats 25 or more words in a row from
  The Judge's instructions, or holds a file path. Before, the phrase "criticism of Israel like" in one correct
  reason held a whole group (`de_flagged_pos21001-21500`, held 08:31).
- Repeated-reason check (early and at the end of a round): copies of one message that differ only in their
  links count as one post. Before, six copies of one campaign post stopped `de_flagged_pos22501-23000` at 269
  of 500 rows (10:59).
- The held group was checked again and delivered (19 of 19 client-file checks); its held files moved to
  `runs/_archive/held-before-check-fixes-20261203/`. A second round over the 231 unjudged rows was planned.
  134 checker tests pass (4 new). Backup of the replaced files: `runs/_archive/before-check-fixes-20261203/`.

### 2026-12-02, afternoon — the worker delivers in the client format (installed 15:31 with the owner's yes)

- Every finished group: the client file (sender's sheet with the sender's own formatting, 24 report columns, 8
  SPOT columns, role names with version numbers, no empty cell) and a delivery evidence PDF in `out/`; the internal
  27-column report, details and checks in `details/`. New `checker/client.py`, `evidence.py`, `formats.py`; a
  written file is checked again (19 checks) and rebuilt once if needed; a model missing from the register holds
  the group.
- Format files: the sender's formatting per group, made once from the original (`checker formats`); `split` makes
  them by itself.
- The 26 groups delivered before were written again from saved answers; the 27-column files moved to
  `superseded/de/27-column-before-client-format-20261202/`. 130 checker tests pass.

### 2026-12-02 — model server on one request slot; client delivery rules

- The model server now runs with one request slot (`OLLAMA_NUM_PARALLEL=1`). `script/ollama-serve-guard.sh` was
  rewritten to keep the setting across restarts: it restarts the Ollama app at most once per start of the Mac.
  8 new tests (`checker/tests/test_ollama_guard.py`); 117 checker tests pass.
- Memory guard: swap-growth limit raised from 6 GB to 16 GB (free memory under 8% still pauses). After every
  load the model server's cache of past requests overshoots once and then settles; at 6 GB the guard reloaded
  the model at that peak and so restarted the overshoot (47 reloads, 571 GB written to swap on 2026-12-02 night).
  A new test covers it; 118 checker tests pass.
- New register of the AI roles and the models behind them: `docs/MODEL_VERSIONS.md`, `docs/model_versions.json`.
- First client delivery prepared by hand (not by the worker): the sender's sheet plus the report columns with
  role names instead of model names, no empty cell, a covering letter and a delivery evidence record.

### 2026-12-01, evening — nightly 01:00 restart (installed with the owner's password)

- New system job `com.spot.nightly-restart` (`checker/ops/spot-nightly-restart`, installer
  `install-nightly-restart.sh`): 01:00 local time, only inside 01:00–01:14, once a day, never within 30 minutes
  of a start; the program is installed root-owned. Replaces the removed `com.spot.nightly-reboot`, which could
  restart repeatedly and ran a user-editable script as root.
- `checker/ops/check_after_restart.py` reports whether SPOT came back by itself.
- 109 checker tests pass (12 new).
- At 17:53 the Mac restarted (started by macOS Software Update, not by the job); SPOT came back by itself, first
  row 45 s after the start, no row lost or failed.
- 2026-12-02 01:00: the job restarted the Mac by itself; SPOT judged again 57 s after its last row. The same night
  the Mac wrote 571 GB to swap (cause unknown, evidence §12).

### 2026-12-01, evening — established report layout restored (installed on the owner's approval)

- The rebuild below had replaced all 24 columns SPOT adds, renamed the sender's tab to `Results` and added a
  `Summary` tab. The owner had asked for the reports not to change.
- A report is again the sender's workbook plus the 24 established columns. Ten stay empty: no second model,
  judge, score or policy file exists. `Flags` carries the new checker's codes; `Review Required` is `YES` only
  when SPOT could not decide; a row that was not assessed gets no category.
- The 14 `SPOT ...` columns and the summary moved to `box/details/<language>/<report>.spot-details.xlsx`;
  `.checks.json` moved there too. `out/` holds reports only.
- The check `original_columns_unchanged` now also proves the column names and order and that each row's
  `Row Hash` is on its own row. 97 checker tests pass.
- The five delivered groups (2,100 rows) were written again from saved answers. Files in the replaced layout
  are in `box/superseded/de/`.
- Not restored: the old PDF reports. Evidence: `docs/EVIDENCE_2026-12-01.md` §15.

### 2026-11-30 to 2026-12-01 — new checker, 24/7 operation, app refactored

**Replaces the three-lane pipeline** (`src/`, `backend/`), which is kept but no longer runs.

- New package `checker/`: intake that keeps every cell; one blind `qwen3.8:27b` call per post; verdict and
  dispute type set by code; quote must come from the post; append-only rounds in SQLite; 13 automatic batch
  checks with held output; early stop inside a round; language packs (German tested); memory guard.
- Released judging version `p4-788a9ce0de66` (owner decision despite one pre-set mark missed by one post).
- Quote check: a copied LinkedIn screen-reader label (`hashtag` line) no longer makes a quote unbacked.
- Result sheets gained `SPOT Test Support` and `SPOT Test Evidence`.
- 24/7: launch agent `com.spot.checker` (`spot-checker`); pause that survives a reboot; pause after two bad
  batches or five program errors; new sheets ahead of the backlog; one batch at a time; swap/memory log.
- `split` queues a large sheet's flagged rows in batches, verified cell by cell, registered as one job.
- German sheet: rows 1–500 delivered; rows 501–32,581 queued in 65 batches.
- App `0.6.0` (`app/macos/`): the original app refactored onto the checker. Kept: six pages, metric cards
  with trend lines, Live Run bar, menu shortcuts, appearance setting. New: whole-job view with a map of all
  batches, every row browsable with evidence, reports of their flags against SPOT, batch checks and rounds,
  health check. Removed: human case decisions, sign-off, reviewer identity, threat PDFs, review-mode run
  start, watch-folder choosing, run deletion. Build no longer bundles the old backend; install keeps the
  replaced app.
- Old model services (JEV decision, Apertus, JEV retraining) disabled; background items given meaningful names.
- Documentation rewritten; evidence added under `docs/evidence/2026-12-01-rebuild/`.
- Rows where the other system's category is empty (29,443) are checked too, queued after the others in the
  same job (`split --rows without-category`). Their verdict is `no_flag`; they are kept apart from agreement
  and dispute rates; the category-mix check compares only like with like; the `unsure` limit and test support
  were adapted. App: two segment groups, "No category" review filters and report counts.
- Tests: 90 checker tests. **Not met:** running without swapping. **Not tested:** days of running, a reboot.

## Unreleased (earlier, before 0.5.2 was committed)

### 2026-11-11 — operator safeguards, case/report cockpit, classifier route swap

- Committed the previously uncommitted operator-safeguards work as ten reviewable commits: SSOT 0.4, failure policy and review routing, human case decisions and threat reports, automatic any-positive reporting, native reports surface, contract regressions, CI, and documentation reconciliation.
- Swapped the governed classifier route to `ollama://gemma2:9b` with `ollama://qwen2.5:7b` as the independent verifier, on 300-row same-sample evidence: binary recall 0.788 -> 0.936, six-way macro-F1 0.270 -> 0.323, +44% per-row latency.
- Re-ran the 30-row German acceptance under the new route: reference agreement 26.67% -> 40.00%, macro-F1 0.1755 -> 0.3201, zero analysis failures. Formal acceptance remains held; see `docs/ACCEPTANCE_EVIDENCE_2026-11-11.md`.
- Recorded the reference-label audit as a material limitation: `Structural Antisemitism` is 83.5% Israel/Zionism-framed in the approved workbook, so reference agreement is not an accuracy estimate.
- Rebuilt and reinstalled `/Applications/spot.app` from the committed tree; the bundled `classifier.py` is verified byte-identical to the repository.
- Split test-only dependencies into `requirements-dev.txt` (`httpx2`, `pypdf`) and made CI resolve the same set instead of patching requirements at install time.
- Refreshed `ssot/ssot.example.json` to the current contract, aligned `FOUNDATION.md` and `DESIGN.md` to the 0.5.2 / SSOT 0.4 baseline, moved the automatic-reporting clause out of "Explicit Non-Goals", and normalized machine-specific absolute paths across all documentation.
- Disabled automatic AI reporting for the active interrupted run and kept it frozen pending a restart under the new route.

### 2026-11-08 — cockpit reports, human threat decisions, acceptance evaluation

- Added native Reports with case totals, paginated cases, and generated threat report history; attached the German baseline and comparison summaries to their run records.
- Added explicit human confirmed-threat / false-alarm / unresolved decisions with closed-taxonomy categories, evidence-bound write tokens, immutable decision history, and evidence-change invalidation.
- Added gated `{spot}` PDF generation with original post, saved human finding, model evidence, identities, timestamps and hashes; added the pinned `reportlab` dependency and PDF regressions.
- Added mandatory failure review, zero-confidence failure placeholders, and shared safety enforcement at canonical persistence and workbook boundaries.
- Added SSOT 0.4 automatic any-positive AI reporting and its governed preference rules.
- Consolidated `{spot}` into a native-only macOS delivery baseline; removed the server-rendered browser operator UI and browser appliance startup path.
- Added native acceptance smoke coverage at `app/macos/native_acceptance_smoke.py`.
- Rebuilt active operator, acceptance, benchmark, and production docs around the native macOS surface.

## 0.5.2 - 2026-05-11

- Added the bounded `{trinity}` / `{train}` export seam so reviewed run rows feed the review-policy loop (`src/trinity_spot_bundle.py`, `export-trinity-spot-bundles`).
- Limited export eligibility to reviewed rows with saved `confirm` or `adjust` decisions.
- Promoted the workspace baseline to `0.5.2` and the pipeline marker to `mvp-0.5.2` across version surfaces, native bundle metadata, and maintainer docs.

## 0.5.1 - 2026-05-10

- Promoted the active workspace baseline to `0.5.1` and the pipeline marker to `mvp-0.5.1`.
- Rewrote active README sections so the repository no longer reads as a public open-source distribution; documented the source-checkout install, update, removal, and maintenance path.
- Aligned the client package, developer handover, runbook, and baseline docs to the same maintainer/support posture.

## 0.5.0 - 2026-05-07

- Renamed the native macOS app source root from `app/spot-app` to `app/macos`.
- Aligned active workspace version markers to `0.5.0` and pipeline markers to `mvp-0.5.0`.
- Documented the native supervisor baseline, repo layout, generated native build folders, and maintainer-facing source-of-truth paths.
- Clarified that `app/macos/.build/` and `app/macos/dist/` are generated outputs and not source-controlled project structure.

## 0.4.0 - 2026-03-18

- Implemented the local browser operator workflow for upload intake, run status, review, row inspection, artifact retrieval, and sign-off.
- Added local auth/session gating, run recovery operations, and a supported browser appliance startup path.
- Added deterministic browser integration smoke coverage and productionization contracts/docs.
- Normalized the workspace baseline to `0.4.0` and separated historical `0.3.2` acceptance evidence from the live template.

## 0.3.2 - 2026-03-18

- Added the local-hardware benchmark checklist.
- Added the structured UAT checklist.
- Added the acceptance evidence template for benchmark and client sign-off capture.
- Added a developer-facing repo handover readme aligned to the current `{spot}` baseline.
- Promoted the workspace baseline to `0.3.2` while keeping `v0.3.1` as the latest shipped release.

## 0.3.1 - 2026-03-12

- Promoted SSOT to `0.2` and made runtime routing/security defaults explicit in `ssot/ssot.json`.
- Switched {spot} architectural baseline to Apertus-first classification on MLX.
- Made lane defaults derive from SSOT instead of duplicated hard-coded literals.
- Added explicit `backend://model` model-spec support for evaluation and mixed-backend runs.
- Fixed audit reporting so MLX/Apertus runs record the resolved classifier route instead of being mislabeled as Qwen.
- Updated output workbook metadata so `Model Version` reflects the resolved runtime route used for each row.
- Added loopback-only Ollama security guard with explicit opt-out via `SPOT_ALLOW_REMOTE_OLLAMA=1`.
- Rewrote architecture/foundation/runtime docs to match the real implementation baseline.

## 0.3.0 - 2026-02-28

- Added full classify monitoring workflow UI at `/classify-monitor`.
- Added classify process control endpoints:
  - `POST /classify/start/{run_id}`
  - `POST /classify/pause/{run_id}`
  - `POST /classify/resume/{run_id}`
  - `POST /classify/stop/{run_id}`
  - `GET /classify/status/{run_id}`
- Added PID auto-discovery so monitor/control also works for classify runs started outside UI.
- Hardened MLX output handling for unstructured model responses:
  - deterministic category extraction guardrails
  - controlled explanation fallback
  - `UNSTRUCTURED_MODEL_OUTPUT` flag
- Installed and pinned MLX runtime dependencies in project requirements.
- Upgraded project documentation to production handover quality.

## 0.2.0 - 2026-02-27

- Replaced `HATORI_*` routing keys with `{spot}` runtime routing keys, with legacy compatibility aliases retained during migration.
- Removed writer lane from {spot} architecture.
- Added explicit {spot} lane model: `classifier`, `drafter`, `judge`.
- Added optional MLX backend support for classifier and judge lanes.
- Added backend fallback behavior for classifier/judge/drafter routing failures.
- Kept closed-set taxonomy enforcement and fallback category controls intact.
- Preserved deterministic ensemble logic and minority-report evidence.
- Updated documentation for workflow, guarantees, and versioning boundaries.

## 0.1.0

- Initial SSOT-aligned MVP pipeline.
- Deterministic single-label classification.
- Deterministic evaluation framework (single vs ensemble).
- Agent Eval UI with near-real-time progress tracking.
