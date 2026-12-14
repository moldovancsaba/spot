# International English (en-INTL: US, UK, Canada, Australia, global): background for judging English posts

This is the long version, with sources. The model gets condensed versions in
`checker/languages/en.language.txt` and `checker/cultures/en-INTL.txt`. Every entry states what a reference
means, when using it is antisemitic, and when it is not. Never a word list: the model always judges the author's
stance and the whole post.

**Dataset profile (`spot_box/in/English_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 13,029 rows (0 empty text), 9,966 unique normalized texts (3,063 exact repeats, 23.5% saved by reuse).
- Median length 279 characters; 10.9% short (< 60 chars); 189 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit comfortably in `num_ctx=12288`.
- Platforms: global social media (`facebook.com` 43%, `instagram.com` 19%, `threads.com` 18%, `tiktok.com` 10%,
  `youtube.com` 4%, `bsky.app` 2%, `x.com` 2%) — international Anglosphere, not a single country.
- Language purity: ~98.9% English (about 1.1% / ~149 rows carry non-English text from multilingual collector tags).

**Sources:**
- IHRA Working Definition of Antisemitism and Working Definition of Holocaust Denial and Distortion (`spot_box/IHRA/`);
- APL / TEV canonical category guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`);
- Shared decisions register (`docs/knowledge/DECISIONS.md`: C1–C4, O6–O9, D1–D2);
- USHMM Holocaust Encyclopedia; Yad Vashem; Community Security Trust (CST, UK) antisemitic discourse reports;
  Anti-Defamation League (ADL) Glossary of Extremism and Hate; FBI Threat Intimidation Guide (English,
  `spot_box/FBI/Threat-Intimidation-Guide/threat-intimidation-guide-english-022322.pdf`).

## Coded language, slurs and obfuscation

- **Leetspeak and obfuscated spellings:** `j3w` / `j3ws`, `zi0nist` / `z1onist` / `zi0s`, `israhell`, `zionazi`,
  `jewtube`, `jewsa` are deliberate evasions of platform moderation for Jews, Zionists, or Israel. Judge the
  underlying meaning and the author's stance normally.
- **Triple parentheses `(((...)))` ("echo"):** online code marking someone or an institution as Jewish to suggest
  secret Jewish control or target them for harassment. **Latent Antisemitism** (or **Conspiracy Theories** when
  paired with a control/plot claim). Quoting it to explain or condemn it is **Not Antisemitic**.
- **"Small hats" / "tiny hats" / "early life" / "the noticing" / "juice":** modern social-media dogwhistles
  referring to Jews (kippah, Wikipedia "Early life" section used to single out Jewish ancestry, "noticing" alleged
  Jewish control, phonetic substitute for "Jews"). **Latent Antisemitism** (or **Conspiracy Theories** if alleging
  coordinated Jewish power) **only when context shows Jews are meant**. Ordinary references to hats, juice, or
  noticing unrelated things are **Not Antisemitic**.
- **"109 countries" / "109" / "110":** antisemitic trope claiming Jews were expelled from 109 countries because they
  deserve persecution, often hinting at a "110th". **Classical Antisemitism**.
- **"Shylock" / "kike" / "Christ-killer":** direct antisemitic slurs or religious libels. Calling Jews or others
  "Shylock" as a greedy-Jew slur is **Classical Antisemitism**; discussing Shakespeare's *The Merchant of Venice*
  in literary/historical context is **Not Antisemitic**. Calling Jews "Christ-killers" or blaming Jews for
  crucifying Jesus is **Anti-Judaism**.
- **"Goy" / "goyim":** Hebrew/Yiddish word for non-Jew. Neutral in Jewish religious/cultural usage (**Not
  Antisemitic**); used sarcastically to claim Jews despise or exploit non-Jews (e.g., "goyim cattle", "shut it
  down, the goyim know") is **Classical Antisemitism** or **Conspiracy Theories** depending on the dominant claim.

## Holocaust denial, distortion and glorification

- **Denial slang & fabricated figures:** `holohoax`, `6 gorillion`, `271k` / `271,000` (a falsified Red Cross
  document myth claiming only 271,000 Jews died in the Holocaust), "wooden doors", "swimming pool at Auschwitz",
  or calling the Holocaust an extortion scam ("Holocaust industry" used to call it fabricated). **Holocaust Denial**
  (takes absolute priority over other categories per C1).
- **Glorification / justification of the Holocaust:** `#6mwe` ("6 Million Wasn't Enough"), `#hitlerdidnothingwrong`,
  `#iloveholocaust`, `#holocaust_was_right`. Expressing support for or wishing more Jews were murdered in the
  Holocaust justifies/glorifies the genocide and incites violence against Jews: **Holocaust Denial** when
  justifying/praising the Holocaust itself, or **Classical Antisemitism** when the dominant message is a direct
  call to kill Jews today.
- **Not antisemitic:** Holocaust education, museum posts, memorial posts, historical research, or condemning denial
  even while quoting denial terms.

## Conspiracy theories in English-speaking discourse

- **ZOG ("Zionist Occupied Government") / `zogbot` / "Jewish cabal" / "Jewish elites" / "Jewish lobby" controlling
  the state:** claims that Western/US/UK governments, media, or finance are secretly controlled by Jews.
  **Conspiracy Theories**.
- **Rothschilds & George Soros:** criticising a named investor, bank, donor, or political campaign is **Not
  Antisemitic**. Presenting the Rothschilds or Soros as Jewish puppet-masters orchestrating wars, migration,
  finance, or world events is **Conspiracy Theories**.
- **Great Replacement / Kalergi Plan / "white genocide":** accusing Jews (explicitly or via coded Jewish
  architects) of orchestrating demographic replacement of white/European populations is **Conspiracy Theories**.
  General immigration criticism without blaming Jews is **Not Antisemitic**.
- **9/11 ("Jews did 9/11", "dancing Israelis"), COVID/vaccine Jewish plots, and *Protocols of the Elders of Zion*:**
  blaming Jews for 9/11, pandemics, or citing the *Protocols* as true is **Conspiracy Theories**.
- **Khazar myth ("fake Jews", "Khazarian mafia"):** claiming modern Ashkenazi Jews are fake/Khazar impostors
  controlling the world ("Khazarian mafia") is **Conspiracy Theories**; denying Jewish peoplehood or calling Jews
  "fake Jews" to delegitimise them is **Classical Antisemitism** (or **Anti-Israel** when used to deny Israel's
  right to exist).
- **Transatlantic slave trade myth (`#jewssellingblacks`):** claiming Jews collectively orchestrated or ran the
  transatlantic slave trade is **Classical Antisemitism** / **Conspiracy Theories**.

## Anti-Judaism

- **Talmud demonization:** fabricating or distorting Talmud quotes to claim Judaism teaches hatred, pedophilia,
  murder, or deception of non-Jews is **Anti-Judaism**. Academic, religious, or neutral discussion of the Talmud
  is **Not Antisemitic**.
- **Religious libels:** "synagogue of Satan" applied to Jews, calling Jews "satanic" or "demonic", or accusing
  Judaism of ritual murder (blood libel) is **Anti-Judaism** (or **Classical Antisemitism** when purely racial/hatred).

## Israel, Gaza, campus & boycott debates (US / UK / international)

- **Shared core rules (p8, C2, C4, D1, D2) apply identically:**
  - Author's own claims of genocide, ethnic cleansing, apartheid, "ethnostate" used as delegitimization, "Zionism is
    racism", "Zionazi", "Israhell", "terrorist state", "babykillers", "Death to Israel", or endorsing a blanket
    boycott of Israel (BDS, cultural boycotts such as "No Music for Genocide") → **Anti-Israel**.
  - "Globalize the intifada" / "intifada revolution": endorsing violent uprising against Jews or Israelis is
    **Anti-Israel** (or **Classical Antisemitism** when targeting Jews globally); reporting on a campus debate or
    condemning the slogan is **Not Antisemitic**.
  - "Hasbara": Israeli public diplomacy / PR. Criticising Israeli government PR is **Not Antisemitic**; dismissing
    any Jewish person's voice or antisemitism complaint as paid "hasbara" conspiracy is **Anti-Israel** / **Conspiracy Theories**.
- **Major false-alarm guards in English data:**
  - Posts discussing `antisemitism`, `blood libel`, `ADL`, `#jewishprivilege`, or campus controversies **in order to
    report news, educate, or condemn antisemitism** are **Not Antisemitic**.
  - Plain neutral news reports, protests inside Israel, criticism of named Israeli/US/UK politicians or policies,
    and Jewish community discussions are **Not Antisemitic**.
  - Public-figure controversies (e.g., news coverage of statements by doctors, academics, or politicians): judge
    the **author's own stance**, not the quoted person's words.
