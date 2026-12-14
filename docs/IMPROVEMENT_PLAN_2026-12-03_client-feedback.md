# Improvement plan after the first client feedback (2026-12-03)

Status: **proposal**. Steps that change live {spot} need the owner's yes.
Progress: **I2 drafted 2026-12-03** in `runs/dev/judge-instructions-20261203/` (version `p5-4eff4f4794b3`, record in
its `CHANGES.md`); not tested on posts, not installed. Live {spot} still uses `p4-788a9ce0de66`.

## 1. What the client said (summary, from their Hungarian message)

The client read the original posts where their category and ours differed and made their own decision.

1. **{spot} is too lenient on Anti-Israel antisemitism.** It relies on the IHRA definition but does not really use
   the definition's **11 examples** ("scenarios"). It struggles to tell legitimate criticism of Israel from
   cleverly hidden antisemitism.
2. The 11 IHRA examples, and **statements used in survey research** that measure a dimension of antisemitism, would
   help. Example: an author called **Zionism racism**. A TEV study (Kovács & Fischer) used the statement
   "Zionism is essentially a variety of racism"; whoever agreed was counted as antisemitic.
3. **The reverse error also happens: item 108.** The author fiercely opposes pro-Hamas marches in German cities that
   twist the meaning of 7 October and compares them to the Kristallnacht marches. {spot} called it Anti-Israel
   antisemitic; it is the opposite, the author opposes hostility to Israel.
4. **What works:** factual, news-like reports of an anti-Zionist or antisemitic event are correctly Not
   antisemitic, because the poster reports and does not give their own opinion.

## 2. What our own records show (2026-12-03, 22,350 German rows judged)

| | Rows |
|---|---:|
| Their category Anti-Israel | 8,396 |
| — we agreed (Anti-Israel) | 2,748 (33%) |
| — **we said Not Antisemitic** | **4,423 (53%)** |
| — we chose another antisemitic category | 838 |
| — we were unsure | 351 |
| All rows "they say antisemitic, we say not" | 5,031, of which **4,423 (88%) are their Anti-Israel flags** |
| All rows "they say not antisemitic, we say antisemitic" | 1,858: Holocaust Denial 673, Classical 461, **Anti-Israel 430** (item 108 is one), Conspiracy 168, Latent 109, Anti-Judaism 17 |

The client's first point is the largest single source of disagreement in the whole job.

## 3. Why it happens

1. **Our instructions shortened the client's own guide.** `docs/evaluation/APL_GUIDE_2026-11-19.md` (the client's
   "Kategórialeírások AI-hoz") calls the **IHRA 11 examples binding** and counts **"Israel as a racist project"** as
   delegitimization. The Judge's instructions (`checker/prompts/base.txt`, version p4-788a9ce0de66) keep only one
   line for Anti-Israel: delegitimization, demonization, double standards. The 11 examples are not there, and
   "racist" is not mentioned. Example 7 of the IHRA list is exactly the client's case: denying the Jewish people
   self-determination, for example by claiming that the existence of the State of Israel is a racist endeavour.
2. **"Nazi or Holocaust equations" is checked without asking at whom it is aimed.** Item 108 compares pro-Hamas
   demonstrators with Nazi marchers to condemn them. The instruction treats the comparison as demonization of
   Israel without checking the target and the author's stance.
3. **Our test could not see this.** The answer key behind the test figures was made by AI, not by people, and it
   shares the same leniency. So the test said that when the client flags a post and we say "not antisemitic",
   the answer key agreed with us 46 times of 53 ("strong"). The client's review contradicts exactly this figure.
   **The Judge Score and Test Support shown for these rows overstate how reliable they are.**
4. What already works, reporting is not endorsement, comes from an explicit rule in the instructions and must stay.

## 4. Improvements, in order

### I1. Get the client's decisions as data (owner, with the client)

- A sheet with, for each row they reviewed: **Item number** (or `SPOT Result ID`), **their final category**, and
  optionally a short note. This is the first returned analysis (plan 5.4) and the only human answer key we have.
- The **survey statements** the client mentioned (the Kovács & Fischer TEV study and similar), as a document.
  {spot} uses them as meaning-level guidance, not as word lists.
- Ask them also to look at a sample of the **1,858 rows where we found antisemitism and they did not**, especially
  the 673 Holocaust Denial and 461 Classical rows: the feedback did not cover these.

### I2. New Judge instructions (built in a separate copy; live {spot} untouched)

- Write out the **IHRA 11 examples** as plain descriptions of what an author does (from the IHRA page the client
  linked and from their guide), each with the context that makes it count and when it does not count.
- Under delegitimization, state explicitly: **calling Zionism or the existence of Israel racist** is Anti-Israel
  antisemitism (IHRA example 7; the TEV survey statement).
- Add the client's survey statements once received (I1), as positions an author endorses, never as words.
- Add a **target and stance check** before any category: who is attacked; does the author endorse or oppose it.
  A Nazi comparison counts only when it is aimed at Israel, Israelis, Zionists or Jews. Comparing antisemites,
  Hamas supporters or other haters with Nazis is condemnation: Not Antisemitic (item 108).
- Keep: reporting, quoting and condemning are Not Antisemitic (point 4 of the feedback).
- Optional: The Judge names the IHRA example it relies on, so the explanation shows the reason; this changes the
  answer format and is decided after the first measurement.
- No word lists (owner's rule): every rule says what the author does, in what context, and when it does not count.

### I3. Automatic check before switching

Pass marks written down before the run, then the old and the new instructions are run on:

- the rows the client decided (from I1), a part of them kept back;
- the 197-post answer key, to see that nothing else gets worse;
- news-like reporting rows the client confirmed as correctly Not antisemitic.

Marks (to be fixed with the owner): agreement with the client's decisions on Anti-Israel rows clearly better;
no more false alarms on rows the client calls not antisemitic; reporting rows stay Not antisemitic; mean time per
row stays under 10 s. Running both versions on about 600 rows needs about 1.5 hours of the model: the live worker
pauses for it, or it runs at night (owner's yes).

### I4. Release, and judge the affected rows again

- Switch The Judge to the new instructions (new prompt version; The Judge v1 stays the same model). Every later
  file and evidence record shows the new version.
- **Before switching:** a change of instructions today stops the open round and can pause the worker (plan 5.2).
  The switch is made between two groups, or after 5.2 is installed.
- The rows not yet judged (about 39,700, including the 29,443 without a category) get the new version directly.
- Rows already delivered are judged again as a new round, in this order: the 4,423 "they Anti-Israel, we not"; the
  430 "we Anti-Israel, they not"; then the rest of the 22,350. About 8 s per row: the first two groups take about
  11 hours, everything about 2 days. Each group is delivered again (round 2 file and evidence, stating the change).

### I5. Honest test figures

- Until the client's decisions are counted: the evidence record and the letter say that, for Anti-Israel rows, the
  client's review disagrees with the answer key, and Test Support for "they antisemitic, we not" is not shown as
  strong.
- Once I1 arrives: Judge Score, Confidence Score and Test Support are recounted from the client's decisions
  (human), not from the AI answer key.

### I6. Make it a loop

Every later review from the client goes into `returns/<language>/` and runs through I3–I5 by itself (plan 5.4). The
change log in the client's guide ("Any doubt, APL experts correct it, and the correction feeds learning") is the
same idea.

## 5. What is needed, from whom

| Item | From |
|---|---|
| The client's row decisions (I1), in a sheet | client, via the owner |
| The survey statements and the TEV study reference | client |
| A look at a sample of the 1,858 reverse rows | client |
| Yes to build I2 in a separate copy | owner |
| The pass marks for I3, and when the model may be used for the check | owner |
| Yes to release (I4) and to judge delivered rows again | owner |

## 6. Order and time

| Step | Can start | Takes |
|---|---|---|
| I2 new instructions, I5 wording | now | a few hours of building |
| I1 client data | now (owner asks the client) | depends on the client |
| I3 check | when I1 and I2 are ready | about 1.5 hours of model time |
| I4 release, then judging again | after the owner's yes | about 11 hours for the 4,853 most affected rows |

## 7. Risks

- **Over-correcting:** stricter Anti-Israel rules can call legitimate criticism of Israel antisemitic. The check in
  I3 includes rows the client calls not antisemitic for this reason.
- **Few human labels:** one reviewer's decisions on one sample. Good to steer, not proof; more reviews later.
- **Speed:** longer instructions are read once per post from the cache; expected cost under 0.5 s per row, measured
  in I3.
- **Rows already sent to the client** keep the old answers until judged again; the client should know which files
  are superseded.

## 8. After the IHRA and BOND sources (2026-12-03, afternoon)

- **p5 tried on the next 500 rows** (items 2380–4568, the same rows judged with p4 on 1 December), in a separate
  copy with live {spot} paused, as a file for the client's next quality check. Halfway figures: of the client's
  Anti-Israel rows, {spot} agrees a little more often (26 of 102 instead of 23); false alarms on rows the client
  calls not antisemitic fell (14 of 103 instead of 19). Final figures: `runs/dev/next500-p5-20261203/summary.json`.
- **The largest remaining gap is one rule, not general leniency:** two thirds of the client's Anti-Israel rows
  that p5 still calls not antisemitic speak of genocide (61 of 92 at 336 rows). IHRA does not name this
  accusation; the client's guide lists it as a sign of Anti-Israel antisemitism, and BOND counts it as "new
  antisemitism". The client is asked to decide (question 5 of the letter). Counted on the post text, not a rule.
- **Candidates for p6** (only after the client's quality check, never as word lists): attributing Jewish origin
  to discredit someone (Classical); old stereotypes relabelled onto Israel or "Zionists" (already covered by
  "hidden antisemitism", to be made explicit); further forms of Holocaust distortion from BOND and IHRA
  (demanding that people stop remembering it, merging its victims with today's Israeli state); the client's
  answers on trivialising comparisons and on genocide accusations.
- Sources and their use: `docs/REFERENCE_SOURCES.md`.

## 9. The client's second feedback (2026-12-03, afternoon, via the owner)

1. **Languages:** 2025: Hungarian, English, German, French, Spanish, Russian, Arabic, Romanian. 2026 in addition:
   Polish, Greek, Swedish, Italian, Dutch, Portuguese, Armenian. The list may still change.
2. **Use Sharansky's 3D test** from their guide as well as the IHRA list. Their message says antisemitism when
   all three hold "at the same time"; **their own guide says when even one holds** ("akár egynek is"), which is
   also the usual reading. p6 follows the guide; the client is asked to confirm.
3. **The German categories were made by the client's AI**, given their category guide but not fully trained.
   A dispute on German rows is therefore not proof of a {spot} error. Their Hungarian categories were made by an
   experienced colleague and will be a stronger reference. Consequence: for German, only the client's human
   review (their decisions, I1) is an answer key; the `Category` column is the other system's flag, as designed.
4. **Wrong calls named:** Conspiracy Theories for conspiracy theories without Jews (Great Replacement, item 761);
   Holocaust Denial for a post on the history of anti-Jewish ideas (ancient Persia, Hamas), and for pro-Israel
   posts that reject the genocide accusation. Our data: on rows their sheet calls not antisemitic, {spot} said
   Holocaust Denial 5 times (first 500, p4) and 9 times (next 500, p5), Conspiracy 3 and 3. p5 does not fix them:
   its reasons show "denying the Gaza genocide" read as Holocaust denial, and stance misread.
5. **p6 drafted** (`runs/dev/judge-instructions-p6-20261203/`, `p6-7dc3afc61dc8`, 1,394 words): the 3D test as
   the guide words it; Conspiracy only with Jewish plotters shown in the post; Holocaust Denial only about the
   Holocaust; defending Jews or Israel, describing the history of hatred of Jews, or mocking the blaming of Jews
   is Not Antisemitic; Jewish origin used to discredit someone is Classical (BOND). Not tested on posts; longer
   instructions may push the time per row over 10 s.
6. **p6 checked on 56 rows** (14:22–14:32, live paused, owner's yes): 14 of the 26 named wrong calls fixed,
   including item 108; no new false alarms on the 10 clean control rows; speed median 8.0 s, mean 10.7 s. Still
   wrong: the Persia post (1078), a pro-Israel post called Anti-Israel, Great Replacement moved to Latent, two
   ironic or pro-Israel posts called Conspiracy. **p7 drafted** with those fixes (`p7-e1b05efc8b6f`, 1,480 words),
   not yet checked. Relativization without Jews (Dresden, expulsions) waits for the client's answer.
7. **p7 checked on the same 56 rows** (14:37–14:47): 16 of 26 named wrong calls fixed (both of the client's named
   examples, the Persia post and the Great Replacement, now right; item 108 right); no new false alarms on clean
   rows; 2 of 10 agreed Anti-Israel rows lost, both genocide accusations (open question 5); median 7.6 s per row.
   Recommended: p7 for the next-500 quality-check file; no further tuning before the client's answers.
8. **p7 on the next 500** (15:04–16:20, live paused, owner's yes): false alarms 18 (p4 38, p5 31), Anti-Israel
   agreements 64 (p4 58, p5 60), 144 of their Anti-Israel still not antisemitic (95 genocide); about 9.1 s per row.
   The client package now carries the p7 file and letter; the p5 versions are superseded. Not sent.
