# Improvement plan after the client's third feedback (2026-12-10)

Status: **plan, not started.** Nothing in live {spot} has changed for this plan yet.
Earlier plans: `IMPROVEMENT_PLAN_2026-12-03_client-feedback.md` (first and second feedback, p5–p7).

## 1. What the client said

The client checked the delivered database again, at random, looking for inconsistencies. In short (full text in
section 9):

- **Good:** {spot} has become **stricter than in the last round: the right direction.** Other mistakes are rare,
  show **no bias in one direction**, and are small in number. In a topic this complex, some will always remain;
  even human coders often disagree.
- **Problem 1, layered texts:** {spot} sometimes fails on "subtler" posts that allude to things rather than say
  them, and that carry several messages at once. Example **item 2397**: the German elite is said to support
  Israel's "militarism, apartheid, ethnic cleansing and genocide" because it shares the völkisch "Lebensraum"
  ideology behind them. Mainly **Anti-Israel**; the Lebensraum allusion also relativizes the Holocaust; **certainly
  antisemitic.** {spot} said not antisemitic.
- **Problem 2, Israel-related antisemitism is still let off.** "Softer" statements do not look anti-Jewish at
  first, but fail Sharansky's 3D test. A text dressed up as criticism of Israel is antisemitic if it
  (1) delegitimises the Jews' right to self-determination, directly or indirectly, (2) demonises the state itself,
  or (3) applies a double standard to it. Example **"The only way to stop the genocide: boycott!"** (item 2433):
  the BDS movement and its full boycott of Israel are widely recognised as antisemitic, including by the client;
  it meets the **double standard**; code it **Anti-Israel**.
- **Summary:** by far most inconsistencies are in Israel-related antisemitism.

This also answers two of our open questions in practice: **one of the three Ds is enough** (the boycott example
rests on the double standard alone), and **a call to boycott Israel counts as Anti-Israel**. On **genocide
accusations** the client's direction is clear (both examples contain one, and the client's guide lists
"népirtás, genocídium" under Anti-Israel), but they did not say whether the accusation alone is enough. See D1.

## 2. What we found in {spot}'s results

- **Item 2397 got worse with p7.** p4 called it Anti-Israel ("demonization of Israel through Nazi equations").
  p7 calls it Not Antisemitic: "the author accuses the German ruling elite … criticizing a government's foreign
  policy … is not antisemitic". **Cause: our own p7 rule "decide at whom the author's hostility is aimed"** (added
  for item 108). p7 picked the German elite as the only target and ignored that the same post demonises Israel.
  A post can attack several targets; hostility towards Israel counts wherever it appears in the post.
- **Item 2433 (boycott):** p7 says Not Antisemitic, "a standard political demand … does not apply double
  standards". p7 has no rule that a boycott of Israel is a double standard. The same short post appears again as
  items 27457 and 83464 (also Not Antisemitic).
- **Size of the gap** (rows with the client's category, newest delivered result per row):

  | | p4 rows | p7 rows |
  |---|---|---|
  | Client's sheet says Anti-Israel | 7,779 | 3,567 |
  | {spot} agrees (Anti-Israel) | 2,585 | 1,349 |
  | {spot} says Not Antisemitic | 4,321 (56%) | 1,816 (51%) |
  | Client's sheet says not antisemitic, {spot} says Anti-Israel | 401 | 166 |

  Among the 1,816 p7 misses, 1,044 mention genocide, 148 expulsion or ethnic cleansing, 85 a Nazi term, 59
  apartheid, 13 a boycott (counted by words **only to size the problem**; {spot} itself never judges by words).
  The genocide accusation is the largest single group, as on 3 December.
- **The database is mixed:** 23,000 delivered rows were judged with p4, 35,443 with p7. The client reviews it as
  one database, so some inconsistency comes from the two versions themselves.
- Live {spot} is **idle** (job finished 9 December), so checks and re-judging cost no live time now.

## 3. Decisions for the owner

- **D1. Genocide accusations.** Recommended: when the **author** accuses Israel (not one politician or one army
  unit) of genocide, ethnic cleansing or apartheid **as their own claim**, that is **demonisation of the state**
  (one D) → **Anti-Israel**. It stays Not Antisemitic when the author **reports** or **quotes** someone else's
  accusation (for example "South Africa accuses Israel at the ICJ") without adopting it. This follows the client's
  guide and this feedback. It moves the largest group of misses; expect several hundred p7 rows to change.
  Alternative: only together with a second sign (Nazi comparison, boycott, denying Israel's right to exist,
  blaming Jews) — smaller change, but the client would likely still see these as misses.
- **D2. Boycott of Israel.** Recommended: a call to boycott **Israel as a whole** (BDS, "boycott Israel",
  "boycott Israeli goods") → **double standard** → **Anti-Israel**, as the client says. (In Germany the Bundestag
  also called BDS antisemitic in 2019.) Boycotting one named company for a specific reason, or reporting on BDS,
  stays a normal judgement.
- **D3. How much to judge again.** Recommended: **all 62,024 rows with the new version**, so the whole database is
  one version and consistent; the rows with the client's category first (32,581 rows, about 2.8 days), then the
  rest (about 2.6 days). About 5.5 days in all at about 7.5 s per row; 24/7, no human needed if step 0 is done.
  Smaller alternative: only the 23,000 p4 rows plus the p7 rows the client calls Anti-Israel (about 2.3 days),
  which leaves the database mixed.

## 4. Steps

0. **Let {spot} run unattended for days** (needed before step 4; about 1–2 hours of work, between groups):
   - the client-file check for model names matches only real model names, not text like "6b", "261b", "35B" or
     "GRANITE" in an explanation (4 groups held by mistake since 4 December);
   - a safeguard pause no longer waits days for a person (it stopped {spot} from 4 to 7 December): it holds the
     problem group and continues with the next, and stops only on a fault that repeats;
   - the early quote check counts only after enough rows (5 of 20 stopped a group on 9 December);
   - release the 4 false holds; finish the 3 stopped groups; owner decides the 81-row last group.
1. **Write p8** in a copy (`runs/dev/judge-instructions-p8-…`), changing p7 only where the feedback points:
   - **the target rule:** hostility towards Israel, Israelis, Zionists or Jews counts wherever it appears in the
     post, even when the post mainly attacks someone else (the German elite, the West, the media). It acquits
     only when the post does not demonise, delegitimise or apply a double standard to Israel anywhere (item 108
     must stay right);
   - **the 3D test in the client's words**, one D enough: (1) denying the Jews' right to self-determination,
     directly or indirectly; (2) demonising the state itself; (3) a double standard. The explanation names the D
     that decided it;
   - **layered posts:** read every claim about Israel or Jews in the post before choosing; an allusion counts
     like a statement (a Nazi concept such as "Lebensraum" applied to Israel is a Nazi comparison, IHRA example
     10, Anti-Israel);
   - **D1** (genocide, ethnic cleansing, apartheid as the author's own accusation = demonisation) and **D2**
     (boycott of Israel = double standard), with the reporting/quoting exception;
   - unchanged: factual reports stay Not Antisemitic; criticism of a policy that meets none of the 3D stays Not
     Antisemitic; Conspiracy and Holocaust Denial limits from p7 stay.
   - Keep p8 about as long as p7 (replace text, do not only add) so the time per row stays under 10 s.
2. **Check p8 on about 110 posts** (live is idle, so no pause; about 15–20 minutes of model time):
   - the client's examples: 2397, 2433, 27457, 83464;
   - the posts behind the earlier feedback (including 108, 761, 1078), which must stay right;
   - 40 p7 misses (client Anti-Israel, {spot} Not Antisemitic), drawn at random across genocide, boycott,
     apartheid/expulsion, Nazi allusion and none of these;
   - 20 posts both sides call Anti-Israel (must stay);
   - 30 Israel-related posts both sides call Not Antisemitic, including factual reports and plain policy
     criticism (must stay clean).
   One run only; if a pass mark fails, one corrected p8 and one more run, then stop and report.
3. **Release p8 into live** (owner's yes): between groups, backup first, record under `released` in
   `languages/de.json` with its basis, tests, worker restart, as done for p7 on 3 December.
4. **Judge again** as decided in D3, as normal rounds of the existing groups, so every file is checked and
   delivered with its evidence record like any other.
5. **Deliver and answer the client:** the new files with a list of the files they replace, a short letter
   (what changed, the 3D rule as they wrote it, D1/D2 as decided, the remaining limits), and one question if D1 is
   decided without them: "Does an accusation of genocide alone count, or only with another sign?"

## 5. Pass marks for step 2 (proposed; the owner may change them)

- Items 2397 and 2433 (and its two copies) Anti-Israel; items 108, 761 and 1078 as before.
- At least 25 of the 40 sampled misses become antisemitic (human coders disagree too, so not all).
- None of the 20 agreed Anti-Israel posts lost.
- At most 2 of the 30 clean Israel-related posts become antisemitic, and none of the factual reports.
- Mean time per row under 10 s, median under 8.5 s.

## 6. Risks and limits

- **False alarms on legitimate criticism.** D1 is the biggest change; the clean controls and the reporting/quoting
  exception are there to catch this. If false alarms rise, D1 falls back to "with a second sign".
- **The client's German categories were made by an AI.** Agreement with them is a guide, not proof. The client's
  own decisions (or the Hungarian human categories) remain the better reference.
- **Tuning on few posts can chase noise** (seen with p6/p7). Hence one check run, fixed pass marks, then release.
- **Speed:** p7 runs at 7.2 s per row on average; a longer p8 may go up. Measured in step 2.
- Swap is lower but not zero (5–6 GB a day while working); a 5.5-day run will show whether it holds.

## 7. Not in this plan

- Word lists of any kind ({spot} judges meaning in context; the word counts above only size the problem).
- Other languages, the combined job file, and committing the code (separate decisions).

## 8. Time

Step 0 and step 1: about half a day of work. Step 2: under an hour including review. Step 3: minutes.
Step 4: about 5.5 days of model time (D3 recommended), unattended. Step 5: a day after step 4 ends.

## 9. The client's message (original, Hungarian) and our translation

> Sziasztok, átnéztem az adatbázist ismételten, véletlenszerűen, az inkonzisztemciákat vizsgálva.
> Amit összességében észrevettem és fennálló problémaként látok az az, hogy a „finomabb”, áthallásos, de nem is
> igazán rejtett, de sokrétű szövegekkel bajban van néha a rendszer. Jó példa az Item number 2397, aminek a magyar
> szövege: „A német uralkodó elit azért támogatja Izrael militarizmusát, apartheidpolitikáját, etnikai
> tisztogatását és népirtását, mert százszázalékosan azonosul ezekkel a bűncselekményekkel és az azok mögött
> meghúzódó, népi-nacionalista „élettér”-ideológiával. Izraelt így abban támogatják, hogy mindazt megtegye, amit
> ők maguk is olyannyira szívesen megtennének, és aminek a megtételére hamarosan maguk is készülnek.” Nos ennek a
> főszövege Anti-Israel, és mivel az élettér-ideológiát is említi (Lebensraum), ezért megjelenik benne ezáltal a
> holokauszt relativizálása, mindazonáltal a tartalmat tekintve ez többynire az Izrael-ellenes antiszemitizmus
> kategóriájába kerülne. Ami biztos, hogy mindenképpen antiszemita a szöveg. A gép viszont nem antiszemitának
> jelölte. Azért emeltem ezt ki külön, mert reprezentál egy általam feltételezett mintaszerűséget, amit a bekezdés
> elején írtam.
> Ami továbbra is elő-elő kerül, az az Izraellel kapcsolatos antiszemitizmus feletti eltekintés. A „puhább”
> kijelentések gyakran először nem tűnnek feltétlenül zsidóellenesnek, azonban Nathan Sharansky által kreált 3d
> teszten nem mennének át. Eszerit akkor antiszemita egy Izrael-kritikának palástolt szöveg, ha 1) delegitimája a
> zsidók önrendelkezési jogát, közvetlenül, vagy közvetetten 2) démonizálja magát az államot 3) double standards –
> kettős mércét alkalmaz vele szemben. Példa az adatbázisból, a tartalom magyar szövege: „Az egyetlen út a
> népirtás megállítására: a bojkott!” – Nos, a BDS mozgalom, és a zászlójukra tűzött Izrael államának teljeskörű
> bojkottja széles körben, így általunk is elismerten zsidóellenes, kimeríti a kettős mérce fogalmi dimenzióját,
> így az Anti-Israel kategóriájába kódolandó. Ez a példa is tehát egy nagyobb dimenzió problémáját ragadja meg,
> amit a korábbi levelemben is említettem, az Izraellel-kapcsoaltos antiszemita tartalmak téves felmentését.
> Azonban ki kell emelnem, hogy úgy látom, az előző körhöz képest szigorodott valamivel a rendszer, ezzel a jó
> irányba fejlődött, viszont ezeket a simításokat az Izraellel kapcsolatos tartalmak pontos kategorizáláshoz
> eszközölni továbbra is szükséges. Természetesen nincs olyan modell (szerintem), ami kiemelkedően pontosan lenne
> képes ezeket kategorizálni, tekintve, hogy többkörös humán annotáció során is sok egyet nem értés akad az emberi
> kódolók között is.
> Summa summarum: az inkonzisztenciák messze döntő többsége az Izraellel-kapcsolatos antiszemitizmus terén
> látható. Vannak még félreértelmezések, elvétve, de ez nem tendenciaszerű torzítás és ez az, ami fontos, valamint
> nem egy nagy volumenű hiba, plusz egy ilyen komplex téma kategorizálásáné ezek azt hiszem óhatatlanul fel-fel
> ütik a fejüket.

Translation: "Hi all, I went through the database again, at random, looking at inconsistencies. What I noticed
overall and see as an ongoing problem is that the system sometimes struggles with 'subtler', allusive — not
really hidden, but many-layered — texts. A good example is Item number 2397, whose Hungarian text is: 'The German
ruling elite supports Israel's militarism, apartheid policy, ethnic cleansing and genocide because it identifies
one hundred percent with these crimes and with the völkisch-nationalist "Lebensraum" ideology behind them. So they
support Israel in doing everything they themselves would so much like to do, and which they are soon preparing to
do themselves.' Its main message is Anti-Israel, and because it mentions the Lebensraum ideology, Holocaust
relativization also appears in it; still, by content it would mostly belong to Israel-related antisemitism. What
is certain is that the text is antisemitic in any case. The machine, however, marked it not antisemitic. I singled
it out because it represents a pattern I suspect, described at the start of this paragraph.
What still keeps coming up is letting Israel-related antisemitism pass. 'Softer' statements often do not look
anti-Jewish at first, but they would not pass Nathan Sharansky's 3D test. According to it, a text disguised as
criticism of Israel is antisemitic if it 1) delegitimises the Jews' right to self-determination, directly or
indirectly, 2) demonises the state itself, 3) applies double standards to it. An example from the database, in
Hungarian: 'The only way to stop the genocide: boycott!' The BDS movement and the full boycott of the State of
Israel on its banner are widely recognised as anti-Jewish, by us too; it fulfils the double standard, so it is to
be coded Anti-Israel. This example also captures a larger problem, which I mentioned in my earlier letter: Israel-
related antisemitic content being wrongly cleared. I must stress, however, that the system has become somewhat
stricter than in the previous round, so it has developed in the right direction, but these refinements are still
needed to categorise Israel-related content accurately. Of course, I think no model could categorise these
outstandingly accurately, given that even in multi-round human annotation there is much disagreement between
human coders.
In sum: the great majority of inconsistencies are in Israel-related antisemitism. There are occasional other
misreadings, but they are not a systematic bias, which is what matters, and not a high-volume error; in
categorising such a complex topic I think these inevitably come up now and then."

## 8. Results (2026-12-10, afternoon)

**Step 0 done** (12:50): held groups no longer pause the worker; the model-name check looks for real model names
only; the category-shift check compares only groups of the same instruction version; early checks start after 50
rows and 8 cases. Two of the four falsely held groups delivered; the other two are now held for a real category
shift and are judged again in step 4. 139 tests pass.

**Step 2: check of p8 on 120 posts** (`runs/dev/p8-check-20261210/`, results in `results_p8_draft1.txt` and
`results_p8_draft2.txt`; item numbers and categories only).

| Pass mark | p8 first draft (`p8-9d82fdda60fd`) | p8 second draft (`p8-4e3c16d9ec77`) |
|---|---|---|
| 2397, 2433 and its two copies Anti-Israel | **pass** (p7 had all four wrong) | pass |
| 108, 761, 1078 as before | **pass** | fail: 1078 became Holocaust Denial |
| at least 25 of 40 misses antisemitic | fail: 22 (p7: 0) | fail: 23 |
| none of 20 agreed Anti-Israel lost | fail: 1 lost (73628) | fail: 1 lost (69768) |
| at most 2 of 30 clean posts flagged, no report | **pass**: 1 flagged (66273), no report | pass: same |
| mean under 10 s, median under 8.5 s | **pass**: 8.4 s, 7.0 s | pass: 8.2 s, 7.0 s |
| posts of the earlier feedback made worse | 1 (3606); 2 wrong Holocaust Denial calls fixed (2168, 3104) | 6 (1078, 2821, 3112, 3606, 3416, 2810) |

- The second draft also counted claims where Israel is meant but not named. It caught one more miss but broke six
  posts of the earlier feedback, so it was dropped. As planned, tuning stopped there.
- Of the 18 misses the first draft still calls Not Antisemitic, about 9 to 11 look right by {spot}'s own reasons
  (for example a call to boycott Iran, a post defending Israel, a report quoting B'Tselem, a book list, a profile
  that documents an activist's views). The client's German categories were made by an AI, so the mark of 25 of 40
  may not be reachable with right answers. The rest are posts where Israel is meant but not named, and vague
  one-liners.
- **Owner's decision (2026-12-10): release the first draft.** Released 13:36; all 62,024 rows planned
  for judging again with p8, groups with the client's category first (about 6 days). Before the decision: Live {spot} still
  judges with p7; nothing has changed there. If released: `runs/dev/judge-instructions-p8-20261210/install_p8.sh`
  (backup, release record with this basis, tests, restart), then `queue_all.py --go` plans all 125 groups,
  rows with the client's category first (about 5.5 days).
