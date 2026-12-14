# International Spanish (es-INTL: Spain and Latin America): background for judging Spanish posts

This is the long version, with sources. The model receives condensed versions in
`checker/languages/es.language.txt` and `checker/cultures/es-INTL.txt`. Never a word list: every entry states
meaning, category mapping, and false-alarm guards, and the model judges the author's stance and the whole post.

**Dataset profile (`spot_box/in/Spanish_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 722 non-empty posts (workbook has 1,013,658 trailing blank Excel rows skipped cleanly by `checker/intake.py`),
  660 unique normalized texts (62 exact repeats = 8.6%).
- Median length 263 chars; 8.3% short (< 60 chars); 11 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit comfortably in `num_ctx=12288`.
- Platforms: Threads (34%), Bluesky (22%), Facebook (19%), Instagram (16%), TikTok (7%), YouTube, X —
  international Hispanosphere (Spain + Latin America).
- Note: a small share (~4–5%) of rows carry non-Spanish collector tags (`educatie antisemita`, Arabic, Hungarian)
  from multilingual social-listening collection.

**Sources:**
- IHRA Working Definitions (`spot_box/IHRA/`) and APL / TEV guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`);
- Observatorio de Antisemitismo (Spain, FCJE); DAIA annual antisemitism reports (Argentina); USHMM & Yad Vashem.

## Coded terms, slurs and religious tropes in Spanish

- **`jázaro` / `jázaros` (Khazar myth — #1 keyword in Spanish 2025 dataset):** Claiming modern Jews are fake
  "Khazars" with no tie to Judaism or Israel, or alleging a "mafia jázara" controlling the world →
  **Conspiracy Theories** (world-control myth) or **Classical Antisemitism** / **Anti-Israel** (delegitimizing
  Jewish peoplehood / Israel's right to exist). Historical discussion of the medieval Khazar Khaganate is
  **Not Antisemitic**.
- **Obfuscations & slurs:** `jud1o`, `jvdío`, `narizón` (big-nose Jewish stereotype slur when aimed at Jews),
  `pinches judíos`, `judío` used as an insult for "stingy/traitorous", `gaseen a los judíos` → **Classical
  Antisemitism**. `pueblo elegido` ("chosen people") used sarcastically to mock Jews is **Classical** / **Latent
  Antisemitism**; neutral religious use is **Not Antisemitic**.
- **Anti-Judaism:** `asesinos de Cristo` ("Christ-killers"), distorted `Talmud` quotes depicting Judaism as evil
  → **Anti-Judaism**. Historical discussion of the Spanish Inquisition or *conversos*/*marranos* is **Not
  Antisemitic** (using *marrano* as an antisemitic slur today is **Classical Antisemitism**).

## Conspiracy myths, Holocaust distortion & Israel discourse

- **Conspiracy tropes:** `los judíos controlan` (governments, press, banks), `élite de banqueros judíos`,
  `lobby judío`, `propaganda judía`, `Plan Kalergi`, `sayanim` (claiming ordinary diaspora Jews act as secret
  Mossad agents), `Los Protocolos de los Sabios de Sión`, and in Latin America the **Plan Andinia** myth
  (claiming Jews plot to seize Patagonia) → **Conspiracy Theories**.
- **Holocaust denial/glorification:** `Hitler tenía razón`, denying/mocking the `Shoá` → **Holocaust Denial**
  (takes absolute priority per C1). Neutral remembrance of the `Shoá` is **Not Antisemitic**.
- **Israel discourse (`sionazi`, `sionazismo`, `israhell`, `malvado apartheid judío`, `holocaustopalestino`,
  `limpieza étnica`, `del río hasta el mar`):** Shared core rules (`p8`, D1, D2) apply — Nazi/Holocaust equations
  against Israel, genocide/apartheid accusations as the author's own claim, or calls to erase Israel are
  **Anti-Israel** (or **Holocaust Denial** when relativizing/inverting the Holocaust itself). Plain news reporting
  or peaceful policy criticism is **Not Antisemitic**.
- **Argentina / Latin America:** 1994 AMIA bombing in Buenos Aires — denying or excusing the antisemitic attack
  or blaming Jews for it is **Classical Antisemitism** / **Conspiracy Theories**; commemorating or discussing the
  investigation is **Not Antisemitic**.
