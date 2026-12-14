# Russia & Russophone discourse (ru-RU): background for judging Russian posts

This is the long version, with sources. The model receives condensed versions in
`checker/languages/ru.language.txt` and `checker/cultures/ru-RU.txt`. Never a word list: every entry explains
meaning, context, and false-alarm boundaries, and the model judges the author's stance and the whole post.

**Dataset profile (`spot_box/in/Russian_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 4,540 rows (0 empty text), 2,111 unique normalized texts (2,429 exact repeats = **53.5% saved by reuse**).
- Median length 319 chars; 14.2% short (< 60 chars); 153 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit comfortably in `num_ctx=12288`.
- Platforms: Facebook (69%), Threads (13%), Instagram (6%), TikTok (5%), YouTube (3%), X (2%), Bluesky, Telegram.
- Language purity: ~99.3% Russian.

**Sources:**
- IHRA Working Definition of Antisemitism and Working Definition of Holocaust Denial and Distortion (`spot_box/IHRA/`);
- APL / TEV canonical guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`) and shared decisions (`docs/knowledge/DECISIONS.md`);
- SOVA Center reports on xenophobia and antisemitism; USHMM Holocaust Encyclopedia ("Soviet Union" / "Babi Yar");
  Yad Vashem.

## Slurs, obfuscations and coded Russian expressions

- **`жид` / `жиды` / `жидовство` / `жiд` / `жiды` / `жыды`:** In modern Russian, `жид` is an explicit antisemitic
  slur (often obfuscated with Latin/Ukrainian `i`, `ы`, or mixed script like `еvреи`). Used by the author to
  insult or attack Jews → **Classical Antisemitism**. Neutral only in historical quotes from Polish/Ukrainian
  or 19th-century literature, or when quoted to condemn/report antisemitism (**Not Antisemitic**).
- **`яхуды` / `пейсатые` / `сионюги` / `сраиль`:** Derogatory slang for Jews (`яхуды` from Arabic *Yahud*,
  `пейсатые` mocking sidecurls *payot*, `сионюги` pejorative for Zionists/Jews, `сраиль` vulgar distortion of
  Israel). Author's own hostility → **Classical Antisemitism** (or **Anti-Israel** for `сраиль`/`сионюги` aimed
  at Israel).
- **`богоизбранные` ("God's chosen"):** Often used sarcastically in Russophone social media to mock or demonize
  Jews as arrogant oppressors. Sarcastic hostility toward Jews → **Classical Antisemitism** (or **Latent
  Antisemitism** when coded); neutral religious/historical use is **Not Antisemitic**.
- **`лохокост` ("Lokhokost" = sucker-caust) & `холокост ложь` ("Holocaust is a lie"):** Explicit Holocaust
  denial/mockery slang → **Holocaust Denial** (takes absolute priority per C1).

## Conspiracy myths and Soviet/post-Soviet tropes

- **`жидомасоны` / `жидомасонский заговор` ("Judeo-Masons") & `евреи правят миром`:** Classical Russian
  conspiracy trope rooted in the Tsarist-era *Protocols of the Elders of Zion* claiming Jews and Freemasons
  secretly control governments, finance, and wars → **Conspiracy Theories**.
- **`жидобольшевизм` ("Judeo-Bolshevism"):** Blaming Jews collectively for the 1917 Revolution, Red Terror, or
  Soviet crimes → **Classical Antisemitism** / **Conspiracy Theories**. Criticising Bolshevism or the USSR
  without blaming Jews is **Not Antisemitic**.
- **"Rootless cosmopolitans" (`безродные космополиты`) & "Doctors' Plot" (`дело врачей`):** Stalin-era
  antisemitic code; endorsing it against Jews is **Latent** / **Classical Antisemitism**; discussing Stalinist
  repression historically is **Not Antisemitic**.
- **Holocaust in the USSR (Babi Yar, Ponary, Soviet memory):** Denying Jewish victimhood during WWII or claiming
  Jews invented the Holocaust → **Holocaust Denial**. Discussing WWII history neutrally is **Not Antisemitic**.
- **Israel-related tropes (`сионофашизм`, `сионацизм`, `жиды нацисты`, `сионизм = сатанизм`):** Calling Israel
  or Zionism fascist/Nazi or satanic → **Anti-Israel** (IHRA example 10 / demonization; **Anti-Judaism** if
  specifically targeting Judaism as satanic).

## False-alarm guards in Russian data

- Neutral/educational/news posts containing `холокост`, `евреи`, `иудеи`, `сионизм`, or `антисемитизм` (or
  debating Israeli/Middle East/Russian/Ukrainian politics in plain words, or condemning antisemitism) are
  **Not Antisemitic**.
- Posts about the Russia–Ukraine war often exchange "Nazi"/"fascist" insults unrelated to Jews or Israel — those
  are **Not Antisemitic** unless Jews or Israel are targeted.
