# France & Francophone discourse (fr-FR: France, Belgium, Switzerland, Canada, Maghreb): background for judging French posts

This is the long version, with sources. The model receives condensed versions in
`checker/languages/fr.language.txt` and `checker/cultures/fr-FR.txt`. Never a word list: every entry states
meaning, category mapping, and false-alarm guards, and the model judges the author's stance and the whole post.

**Dataset profile (`spot_box/in/French_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 83,852 rows (2 empty text, ID column `Item number` recognized by `checker/intake.py`), 82,049 unique normalized
  texts (only 2.1% repeats — largest 2025 dataset, ~8+ days of model time).
- Median length 228 chars; 3.9% short (< 60 chars); 319 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit cleanly in `num_ctx=12288`.
- Platforms: **84.6% X (`x.com`, 70,938 rows)**, Facebook (9%), Instagram (3%), TikTok (2%), YouTube (1%).
- Language purity: ~99.3% French.

**Sources:**
- IHRA Working Definitions (`spot_box/IHRA/`) and APL / TEV guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`);
- CNCDH (Commission nationale consultative des droits de l'homme) annual reports on racism and antisemitism;
  SPCJ (Service de Protection de la Communauté Juive) & LICRA reports; Mémorial de la Shoah (Paris);
- FBI Threat Intimidation Guide — French (`spot_box/FBI/Threat-Intimidation-Guide/threat-intimidation-guide-french-022322.pdf`).

## French slang, verlan, direct slurs and modern X/Twitter codes

- **`feuj` (verlan for *juif*, 3,375 posts) — CRITICAL FALSE-ALARM GUARD:**
  - Everyday colloquial French used neutrally and by French Jews themselves → **Not Antisemitic** when descriptive
    or friendly.
  - Combined with hostility/insults (`sale feuj`, `putain de feuj`, `f*** feuj`) → **Classical Antisemitism**.
- **Direct slurs:** `youpin` / `youpins` (827), `sale juif` / `sales juifs` (3,977), `putain de juif`, `nique juifs`,
  `baise juif`, `chien juif` / `chienne juive`, `saloperie juive`, `saleté juive`, `voleur juif`, `nez sale juif`
  → **Classical Antisemitism** (unless quoted to condemn or report).
- **`dragons célestes` (516 posts on X!):**
  - Borrowed from the manga *One Piece* (where Celestial Dragons are an untouchable ruling caste who destroy anyone
    criticizing them). On French X/Twitter, `dragons célestes` is a widespread modern coded dogwhistle for **Jews**
    alleged to control media, politics, or speech with impunity.
  - Used to refer to Jews / Jewish power → **Latent Antisemitism** (or **Conspiracy Theories** when alleging secret
    control over state/media).
  - Talking about the *One Piece* manga/anime itself → **Not Antisemitic**.
- **`qui ?` ("Who?") & `communauté organisée` / `l'avant-garde`:** French far-right coded dogwhistles popularized
  by Alain Soral and antisemites on social media to imply "the Jews" are behind media/finance/politics. **Latent
  Antisemitism** / **Conspiracy Theories** only when context proves Jews are meant.
- **`peuple élu` ("chosen people", 7,363 posts):** Neutral in religious/historical/community usage (**Not
  Antisemitic**); used sarcastically to mock or blame Jews as arrogant oppressors → **Classical** / **Latent
  Antisemitism**.

## Dieudonné, Vichy, Shoah negationism and French historical memory

- **Dieudonné (`dieudo`, 1,841 posts) and the `quenelle` (`quenelle dieudonné`, 223 posts):**
  - Dieudonné M'bala M'bala popularized the inverted-Nazi-salute *quenelle* gesture and antisemitic Holocaust-mockery
    routines (e.g., *"Shoahnanas"*, *"les chambres à gaz"*).
  - Endorsing his antisemitic routines, performing/praising the *quenelle* against Jews, or mocking the Shoah →
    **Holocaust Denial** (if mocking/denying the Shoah) or **Latent** / **Classical Antisemitism**.
  - Reporting news about Dieudonné's court cases or discussing *quenelle de brochet* (the Lyon dish) → **Not
    Antisemitic**.
- **Vichy regime & Vel' d'Hiv roundup (July 1942):**
  - The Vichy regime collaborated with Nazi Germany in enacting the *Statut des Juifs* and deporting ~76,000 Jews
    from France (including the July 1942 *Rafle du Vélodrome d'Hiver*).
  - Denying or minimizing Vichy's responsibility or defending Holocaust deniers (Faurisson, Garaudy, "détail de
    l'histoire") → **Holocaust Denial**.
- **Dreyfus Affair (1894–1906):** Neutral historical reference is **Not Antisemitic**; invoking it to accuse Jews
  of disloyalty/treason is **Classical Antisemitism**.

## Israel discourse & massive false-alarm guards on French X/Twitter

- **Shared core rules (`p8`, D1, D2):** `mort à Israël` (4,919), `sioniste sale` (4,419), `nique/fuck/baise
  sionistes`, `boycott juifs` (1,088 — note targeting *Jews* directly is **Classical Antisemitism**; boycotting
  Israel as a whole is **Anti-Israel** under D2), `hitler juif` / Nazi equations against Israel → **Anti-Israel** /
  **Classical Antisemitism**.
- **HUGE false-alarm zone (top keywords: `juifs` 16,555, `juive` 14,386, `sionisme` 12,931, `croix gammée` 2,610,
  `libérer la palestine` 1,552):**
  - French X/Twitter contains massive volumes of breaking news, political debate, Jewish community voices, and
    posts **condemning swastika vandalism (`croix gammée`) or antisemitism**. Judge the author's stance carefully:
    condemning antisemitism, reporting vandalism, neutral news, or peaceful political expression without IHRA/3D
    violations is **Not Antisemitic**.
