# Romania (ro-RO): background for judging Romanian posts

This is the long version, with sources. The model receives condensed versions in
`checker/languages/ro.language.txt` and `checker/cultures/ro-RO.txt`. Never a word list: every entry states
meaning, category mapping, and false-alarm guards, and the model judges the author's stance and the whole post.

**Dataset profile (`spot_box/in/Romanian_2025_Filtered_Sent to AI.xlsx`, inspected 2026-12-14, no post text stored):**
- 1,844 non-empty posts (note: workbook has 990,210 trailing blank Excel rows skipped cleanly by `checker/intake.py`),
  1,109 unique normalized texts (735 exact repeats = **39.9% saved by reuse**).
- Median length 320 chars; 7.8% short (< 60 chars); 62 long posts (> 8,500 chars, max 10,003; 0 over 14,000) —
  all fit comfortably in `num_ctx=12288`.
- Platforms: Facebook (57%), X (24%), TikTok (6%), YouTube (4%), Instagram (4%), LinkedIn, VK, Reddit.
- Language purity: ~98.9% Romanian.

**Sources:**
- BOND Monitoring Report on Antisemitism in Romania (`spot_box/IHRA/BOND-Monitoring-Report-Romania-EN-1.0.pdf`
  and `BOND-Monitoring-Report-Romania-RO-1.0.pdf`);
- International Commission on the Holocaust in Romania (2004 Elie Wiesel Commission Final Report);
- Elie Wiesel National Institute for the Study of the Holocaust in Romania (INSHR-EW);
- IHRA Working Definitions (`spot_box/IHRA/`) and APL / TEV guide (`docs/evaluation/APL_GUIDE_2026-11-19.md`).

## The Holocaust in Romania and the Legionary / Antonescu legacy

**Facts (2004 Wiesel Commission):**
- Between 280,000 and 380,000 Romanian and Ukrainian Jews were murdered or died under Romanian state authority
  during WWII: the January 1941 Bucharest pogrom (Iron Guard), the June 1941 Iași pogrom and death trains,
  the October 1941 Odessa massacre, and mass deportations to Transnistria under Marshal Ion Antonescu.
- The **Iron Guard** (*Garda de Fier* / *Mișcarea Legionară* / *Legiunea Arhanghelului Mihail*, led by
  Corneliu Zelea Codreanu and later Horia Sima, organised in *cuiburi legionare*) was Romania's violent
  antisemitic fascist movement. Modern extremist groups such as *Noua Dreaptă* or *Mișcarea Identitară*
  frequently draw on legionary imagery.

**Judging:**
- **Holocaust Denial (distortion / perpetrator exoneration):**
  - Denying or minimizing Romanian state/Antonescu/Iron Guard responsibility for the Iași/Bucharest pogroms,
    Odessa, or Transnistria, or blaming Nazi Germany alone;
  - Glorifying or rehabilitating Ion Antonescu, Corneliu Zelea Codreanu, Horia Sima, or the Iron Guard while
    excusing or praising their antisemitism or Holocaust crimes.
- **Classical Antisemitism:** praising legionary antisemitic violence or inciting hatred against Jews.
- **CRITICAL FALSE-ALARM GUARD (largest risk in Romanian data):**
  - Romanian news, prosecutors, historians, and NGOs frequently publish posts containing `cuiburi legionare`,
    `Legiunea Arhanghelului Mihail`, `Garda de Fier`, `Corneliu Zelea Codreanu`, `Horia Sima`, `Noua Dreaptă`,
    `zvastică`, `cimitir evreiesc`, `instigare la ură`, `antievreiesc`, `iudeofob`, `acte de ură`, `xenofobie`,
    or `neonazist` **to report on, investigate, or condemn** neo-legionary events, vandalism, or hate crimes.
    Reporting, investigating, or condemning these is **Not Antisemitic**.

## Romanian slurs, archaic terms and neutral Jewish terminology

- **`jidan` / `jidani` / `s-a jidovit`:** Explicit Romanian antisemitic slurs (including the verb "turned
  Jewish/greedy"). Author's own insult → **Classical Antisemitism**.
- **`ovrei` / `ovreii`:** Archaic term for Jews, pejorative in modern Romanian speech. Used mockingly or
  derogatorily by the author → **Classical Antisemitism**; neutral only in 19th-century historical/literary
  quotations.
- **`chestiunea evreiască` ("the Jewish question"):** Antisemitic when endorsing exclusionary/conspiratorial
  framing (**Classical** / **Conspiracy Theories**); **Not Antisemitic** in neutral historical discussion.
- **Neutral terms:** `evreu`/`evrei`, `iudeu`, `iudaism`, `sefarzi`, `israeliții`, `idiș`, `Ierusalim`, `cimitir
  evreiesc` are ordinary Romanian words (**Not Antisemitic** unless paired with hostility).

## Conspiracy theories & Israel discourse

- **`NOM` ("Noua Ordine Mondială"), "globaliști", "ocultă mondială", Soros:** Common in Romanian political and
  conspiracy talk; **Not Antisemitic by themselves**. **Conspiracy Theories** only when the post ties them to
  Jews, Zionists, Israel, or coded Jewish terms.
- **Israel / Palestine (`eliberarea Palestinei`, `luptător palestinian`, `terorist evreu`, `sioniste sale`):**
  Shared core rules (`p8`, D1, D2) apply: demonizing Israel/Jews (`terorist evreu`, calling Israel Nazi/genocidal)
  is **Anti-Israel** / **Classical Antisemitism**; plain news or peaceful solidarity without antisemitic tropes
  is **Not Antisemitic**.
