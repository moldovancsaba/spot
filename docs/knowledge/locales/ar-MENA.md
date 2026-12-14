# Arabic (ar-MENA: Modern Standard Arabic and regional dialects): background for judging Arabic posts

This is the long version, with sources. The model receives condensed versions in
`checker/languages/ar.language.txt` and `checker/cultures/ar-MENA.txt`. Never a word list: every entry states
meaning, category mapping, and false-alarm boundaries, and the model judges the author's stance and the whole post.

**Dataset profile (`spot_box/in/Arabic_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 9,971 non-empty posts (ID column `Primary Key` recognized by `checker/intake.py`; 999,520 trailing blank Excel
  rows skipped cleanly), 5,756 unique normalized texts (4,215 exact repeats = **42.3% saved by reuse**).
- Median length 201 chars; 15.7% short (< 60 chars); 171 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit cleanly in `num_ctx=12288`.
- Platforms: Facebook (68%), X (12%), TikTok (9%), Instagram (4%), YouTube (3%), Telegram (2%), LinkedIn, VK.
- Language purity: ~99.2% Arabic across MSA and Egyptian, Levantine, Gulf, and Maghrebi dialects.
- **Note per `docs/LANGUAGES_PLAN_2026-12-10.md`:** Arabic requires a reading-quality check on the 150-post sample
  first (script, dialect comprehension, exact Arabic quote extraction) before running the full 20 groups.

**Sources:**
- IHRA Working Definitions (`spot_box/IHRA/`) and APL / TEV guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`);
- FBI Threat Intimidation Guide — Arabic (`spot_box/FBI/Threat-Intimidation-Guide/threat-intimidation-guide-arabic-022322.pdf`);
- USHMM Holocaust Encyclopedia ("Antisemitism in History: The Arab World"); Yad Vashem.

## Dehumanization, religious slurs, emojis and incitement in Arabic

- **Dehumanizing & animal slurs:** `اليهود أبناء القردة والخنازير` ("Jews are sons of apes and pigs"),
  `اليهود خنازير` / `🐷 + يهود` ("Jews are pigs"), `🐀 + صهيوني` (rat emoji for Zionists/Jews),
  `اليهود ولاد كلب` / `ولاد كلب` (Egyptian/colloquial "sons of dogs"), `اليهود ذئاب` ("wolves"),
  `اليهود سرطان الأرض` ("cancer of the earth"), `صهاينة أنجاس` / `اليهود وسخين` / `قذارة يهودية` ("filthy/impure
  Jews/Zionists") → **Classical Antisemitism** (or **Anti-Judaism** when explicitly invoking religious curse
  theology against Jews/Judaism, e.g. `كنيس الشيطان` "synagogue of Satan").
- **Direct violence & the Khaybar chant:** `خيبر خيبر يا يهود` ("Khaybar, Khaybar, O Jews [the army of Muhammad
  will return]", invoking the 628 CE battle as a modern threat against Jews), `أقتلوا اليهود` ("kill the Jews"),
  `اذبحوا اليهود` ("slaughter the Jews"), `إحرقوا اليهود` ("burn the Jews"), `اضربوا اليهود` ("beat/strike the
  Jews"), `دماء اليهود مباحة` ("Jewish blood is permissible to shed") → **Classical Antisemitism** (IHRA example 1).

## Holocaust denial & Hitler glorification

- **`الهولوكوست كذبة` / `المحرقة كذبة` ("the Holocaust is a lie"):** Explicit Holocaust denial → **Holocaust
  Denial** (absolute priority per C1).
- **`نحتاج هتلر جديد` ("we need a new Hitler"):** Expressing wish for a new Hitler to murder Jews justifies the
  Holocaust and incites genocide → **Holocaust Denial** (glorifying/justifying the Holocaust) or **Classical
  Antisemitism** (calling for killing Jews).

## Conspiracy myths in Arabic discourse

- **`بروتوكولات حكماء صهيون` / `بروتوكولات صهيون` (*Protocols of the Elders of Zion*):** Widely circulated in
  Arabic media and online discourse; citing the *Protocols* as fact → **Conspiracy Theories**.
- **Global control claims:** `اللوبي اليهودي يتحكم`, `اليهود يتحكمون بالحكومات / الإعلام / البنوك / العالم`
  ("Jews control governments / media / banks / the world") → **Conspiracy Theories**.

## Dialect, merging of "Jews" and "Zionists", and false-alarm guards

- **MSA and dialects:** Egyptian (`دول ولاد كلب`, `بكره`), Levantine, Gulf, and Maghrebi dialects often drop
  diacritics and use colloquial spellings (`يهود` / `يهودي` / `صهاينة`). Judge the meaning accurately across
  dialects, and copy the exact Arabic substring from the post for the evidence quote (do not paraphrase or
  translate the quote).
- **Merging Jews and Israel/Zionism:** Arabic political speech frequently uses `اليهود` ("the Jews") when
  discussing Israel. If the post attacks Jews as a people/religion or uses antisemitic slurs/myths, classify as
  **Classical Antisemitism**, **Anti-Judaism**, or **Conspiracy Theories**; if it specifically attacks Israel or
  Zionism under the 3D test, classify as **Anti-Israel**.
- **False-alarm guards:** Neutral news reporting, historical/religious discussion containing `يهودي` / `اليهود`,
  diplomatic analysis, or quoting hate speech in order to condemn or report it are **Not Antisemitic**.
