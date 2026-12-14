# Languages: status board

One line per language. Plan: [`LANGUAGES_PLAN_2026-12-10.md`](LANGUAGES_PLAN_2026-12-10.md). Knowledge:
[`knowledge/`](knowledge/). Stages:
1. files received;
2. notes written;
3. sample run;
4. reference received;
5. checked;
6. released;
7. running;
8. delivered.

| Language | Files (posts) | Core | Own notes | Stage | Reference | Last feedback | Next step |
|---|---|---|---|---|---|---|---|
| German (de) | live job 62,024 + 2025 file 25,905 new | p8 | none | 7 **paused** by owner for Hungarian (`p8-9d82fdda60fd` @ `12,288` aligned, 125 pending rounds ready) | client's AI categories (weak) | 2026-12-10 (third) | resume after Hungarian `hu10` completes; then 25,905 new rows |
| Hungarian (hu) | 2025 file: 12,739 (12,726 with text) | p8 | hu10 (`p8-hu10-fcbc2909cced`) | 7 running (`hu10` @ `12,288`, ~8.7 h left; held until released; 830-post held-out `trust` figures recorded) | TEV database (`client-hu-database-20261211`, 5,493 rows); 200-post experts' spot check ready (`2026-12-14`) | 2026-12-11 (answers in `hu9` draft) | send 2026-12-14 package; test `hu9` + key-word list explanations |
| English (en) | 2025 file: 13,029 (9,966 unique; 189 > 8,500 chars; ~1.1% non-English noise) | p8 | en1 (`p8-en1-b009cfccf209`: `en.language.txt` + `en-INTL.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/en-sample-20261214/en_sample_150.xlsx`) | pending client reference & country scope | none yet | run 150-post `en1` sample (~20 min) & request reference |
| Russian (ru) | 2025 file: 4,540 (2,111 unique, 53.5% repeats; 153 > 8,500 chars) | p8 | ru1 (`p8-ru1-7f3a987c06d7`: `ru.language.txt` + `ru-RU.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/ru-sample-20261214/ru_sample_150.xlsx`) | pending client reference | none yet | run 150-post `ru1` sample (~20 min) & request reference |
| Romanian (ro) | 2025 file: 1,844 (1,109 unique, 39.9% repeats; 62 > 8,500 chars; trailing blanks skipped) | p8 | ro1 (`p8-ro1-606132574476`: `ro.language.txt` + `ro-RO.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/ro-sample-20261214/ro_sample_150.xlsx`) | pending client reference | none yet | run 150-post `ro1` sample (~20 min; check legionary news false-alarm rate) |
| Spanish (es) | 2025 file: 722 (660 unique, 8.6% repeats; 11 > 8,500 chars; trailing blanks skipped) | p8 | es1 (`p8-es1-a2aebfbf3aff`: `es.language.txt` + `es-INTL.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/es-sample-20261214/es_sample_150.xlsx`) | pending client reference | none yet | run 150-post `es1` sample (~20 min) & request reference |
| Arabic (ar) | 2025 file: 9,971 (5,756 unique, 42.3% repeats; 171 > 8,500 chars; `Primary Key` ID; trailing blanks skipped) | p8 | ar1 (`p8-ar1-f0c47bc86018`: `ar.language.txt` + `ar-MENA.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/ar-sample-20261214/ar_sample_150.xlsx`) | pending client reference | none yet | run 150-post `ar1` reading & quote-extraction check (~20 min) |
| French (fr) | 2025 file: 83,852 (82,049 unique, 2.1% repeats; 319 > 8,500 chars; 85% X/Twitter; `Item number` ID) | p8 | fr1 (`p8-fr1-c4e8e647f2a5`: `fr.language.txt` + `fr-FR.txt`) | 2 **notes written**; stratified 150-post sample ready (`runs/dev/fr-sample-20261214/fr_sample_150.xlsx`) | pending client reference | none yet | run 150-post `fr1` sample (~20 min; check `feuj`/X news false-alarm rate) |

Expected for 2026: Polish, Greek, Swedish, Italian, Dutch, Portuguese, Armenian.
