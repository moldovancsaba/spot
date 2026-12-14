# Plan: languages as parallel projects, with shared and local knowledge (2026-12-10)

Asked by the owner on 2026-12-10, after the 2025 files of eight languages arrived in `spot_box/in/`: "make a plan
how to maintain the languages as parallel projects and how to use a collective knowledge that we can use on all
languages, and have language-specific and culture-specific knowledge assigned to specific languages." Hungarian
comes next.

Nothing in this plan has changed live {spot}. The eight files sit in `spot_box/in/`, which the worker does not
watch (it watches `spot_box/check/in/`), so nothing has started.

## 1. What we have

**The eight 2025 files** (columns: ID, Post Text, Keywords, Link; **no client category column in any of them**;
repeats counted ignoring spaces and capital letters):

| Language | Posts with text | Same text more than once | Median length | Model time at 8.5 s per post |
|---|---|---|---|---|
| Hungarian | 12,726 (13 rows without text) | 1,864 (15%) | 195 characters | about 30 hours |
| English | 13,029 | 3,063 (24%) | 279 | about 31 hours |
| French | 83,850 | 1,801 (2%) | 228 | about 8.2 days |
| German | 87,898, of which **25,905 are new** | 2,792 (3%) | 257 | new rows: about 2.5 days |
| Arabic | 9,971 | 4,215 (42%) | 201 | about 24 hours |
| Romanian | 1,844 | 735 (40%) | 320 | about 4 hours |
| Russian | 4,540 | 2,429 (53%) | 319 | about 11 hours |
| Spanish | 722 | 62 | 262 | about 2 hours |

- The German file holds all 62,024 rows of the live job (same item numbers, same text) plus 25,905 more; 251 of
  those repeat a text already judged.
- In total about 152,600 new posts: **about 15 days of model time** on this Mac, after the German re-judge with
  p8 ends (around 16–17 December).
- Without a client category there is no flag to verify: {spot} judges these posts on their own, as it does the
  German rows without a category. The client's keywords only show how posts were selected; {spot} never judges by them.
- Seven more languages are expected for 2026 (Polish, Greek, Swedish, Italian, Dutch, Portuguese, Armenian), so
  the design must hold for about 15 languages.

**How {spot} handles languages today:**

- Folders, checks, evidence records and test figures are already kept per language (`in/`, `out/`, `held/`,
  `details/` each have a language folder; the category-shift check compares only within one language).
- The Judge's instructions are **one text for all languages** (`checker/prompts/base.txt`, tuned on German
  through p8), plus an empty slot for per-language notes (`prompt_notes`). Only German has a language pack.
- The version label is shared: changing the shared text changes every language's version, so every language's
  release record stops matching and its groups are held until it is released again.
- The worker takes rounds **in the order they were planned, across all languages**. A Hungarian round planned
  today would wait behind the 62,024 German rows (about 6 days).
- The intake reads the ID and text columns of seven files as they are; the Arabic file's ID column ("Primary
  Key") is not recognised yet, so row numbers would be used instead of its IDs.
- An untested language's results are held, never delivered, until it is tested or released by the owner.

## 2. The idea: three layers of knowledge

The Judge's instructions for a language are put together from three layers. Each layer has one owner file and
its own version.

| Layer | What it holds | Applies to | Example |
|---|---|---|---|
| **Shared core** | the task; author's stance (endorse or report); the IHRA definition and its 11 examples; the 3D test; the seven categories and their order; the client's decisions that hold everywhere (D1 genocide accusation, D2 boycott); the answer format | every language | "Hostility towards Israel counts even when the post mainly attacks someone else" (learned from German item 2397) |
| **Language** | how the language says things: irony, quoting and reported speech, insults, euphemisms and coded terms **with their meaning**, spelling and script variants | one language, every country where it is spoken | Hungarian: what "holokamu" means and when quoting it is not denial |
| **Culture** (per country) | the country's history, politics, people, events and memory debates that a post may allude to without explaining | one country; attached to its languages | Hungary: 1944 deportations and the role of the Hungarian state; Horthy; Tiszaeszlár; the Soros campaign |

**Where a piece of knowledge goes: three questions.**

1. Would it be true for a post in any language? Put it in the **core**.
2. Is it about how this language expresses something? Put it in the **language** layer.
3. Is it about this country's history, politics or people? Put it in the **culture** layer.

**What every entry must look like.** {spot} is not a keyword search, so no entry may say "word X means category Y".
Every language or culture entry says:
- what the reference means;
- when using it is antisemitic, and which IHRA example or D applies;
- when it is not antisemitic (criticism, reporting, quoting, other meanings);
- its source.

The model still judges the author's stance and the whole post.

> Example of a culture entry (Hungary). In 1944 the Hungarian authorities and gendarmerie, together with the SS,
> deported about 437,000 Jews. A post that blames only Germany, or presents Hungary purely as a victim, so as to erase that
> part, minimises the role of Nazi Germany's allies: Holocaust Denial (distortion). Honouring Horthy is not
> antisemitic by itself; doing it by denying or excusing his part in the anti-Jewish laws and the deportations is.

**Two copies of the knowledge, kept in step:**

- **The knowledge base for people** (`docs/knowledge/`): long, with sources, decisions and history. Files:
  - `DECISIONS.md`: every client and owner decision, its date, source, scope (all languages or one), and the item
    numbers behind it.
  - `LESSONS.md`: what each check and feedback taught us, its layer and its status per language.
  - `locales/hu-HU.md` and the other locales: background with sources.
- **The instructions for the model** (`checker/prompts/`, `checker/languages/`): short, condensed from the
  knowledge base, with a word budget so speed stays under 10 s per post. Core about 1,650 words (p8); language
  notes and culture notes each at most about 300 words, measured before release.

**Languages spoken in several countries.** Each language lists its countries, with one marked as main. Spanish:
Spain and Latin America. Arabic: many countries. French: France, Belgium, Canada and North Africa. Hungarian: Hungary
and the Hungarian minorities next door. The files carry no country, so the main country's notes are included in
full and the others in a few lines. The client is asked whether a country can be named per file.

## 3. Each language is its own project

**Every language has the same parts:**
- an intake (its files and column mapping);
- a language pack;
- its own **check set** (item numbers with the expected answer and where that answer came from; no post text in
  the repository);
- pass marks set before measuring;
- a release record;
- its delivery folders and evidence records;
- its feedback history.

**Versions per language.**
- Each language pack **pins** the core version it was checked with (for example `"core": "p8"`).
- Old core texts are kept, never edited in place (`checker/prompts/core/p8.txt`). So a core change never silently
  changes a language that has not been checked with it.
- A core change rolls out **language by language**: each language runs its own check set with the new core, and
  is released (or not) on its own result. Meanwhile it keeps judging with its pinned core.
- Version labels show the layers, for example `p8-hu1-<check sum>`: core p8, Hungarian notes version 1.
- German keeps its current label `p8-9d82fdda60fd` unchanged. A test makes sure of this, so the live release
  record keeps matching.

**One status board** (`docs/LANGUAGES.md`) shows every language in one table:
- files and rows;
- the pinned core and its own notes version;
- the stage (intake, notes, sample, reference, check, released, running, delivered);
- the reference used;
- the last feedback and the next step.

This board is the only place to look to know where each language stands.

**Shared machine, fair queue.** The projects run in parallel in preparation, checking and delivery, but there is
one model on one Mac.
- The worker needs a **priority per round**, so short check rounds and a new language do not wait days behind a
  large job.
- A **share rule**: for example, after each German group, one group of the next language.
- **Judge repeated texts once** (already built, found 2026-12-10: the answer store reuses an exact repeat with the same version unless a round is marked fresh). With temperature 0 and top_k 1 the same text and version give the
  same answer. The later rows copy the result and say so in their details. This saves about 14,000 posts of the
  new files (about 1.5 days): 53% of Russian, 42% of Arabic, 15% of Hungarian.

## 4. Collective learning: how one language helps the others

1. Feedback comes in (from the client, or a check result).
2. Each point becomes a **lesson** in `LESSONS.md`, with its layer decided by the three questions above.
3. A **core** lesson is written into a new core version, checked on **every released language's check set**, and
   released language by language.
4. A **language or culture** lesson changes only that layer, and is checked on that language only.
5. A lesson proven in one language may be *proposed* for another (for example "a Nazi concept applied to Israel
   is IHRA example 10"). It counts there only after that language's own check, as in `GOLD_SET_PROTOCOL_HU.md`:
   acceptance is always per language.
6. Each language's check set grows with every feedback: the client's named posts are added with their answer,
   so a fix in one place can never quietly break another.

Checks and comparisons run without people. Releases stay with the owner, as now. Later, the owner may allow
a release that meets every pass mark to go live on its own.

## 5. Hungarian first

Hungarian is the client's home language, and their Hungarian categories come from human experts. So
Hungarian can have the strongest reference {spot} has had: better than the German one, which the client's AI made.

| Step | What | Model time | Needs |
|---|---|---|---|
| H1 | Code: layers, pinned core, version labels (German label unchanged), round priority, Arabic ID column; tests | none | owner's yes to install between groups |
| H2 | Knowledge: move today's rules into the core with their sources; write `DECISIONS.md` (D1, D2, the 3D test, earlier client rulings); write Hungarian language notes and the Hungary culture notes from sources | none | sources below |
| H3 | Ask the client for the Hungarian reference: their human-expert categories for these posts, or, if none exist, about 150 posts labelled by their coders | none | owner sends the request |
| H4 | Sample run of about 150 Hungarian posts as a top-priority round in live (results held, because the language is untested): speed, how well the model reads Hungarian, reasons | about 25 minutes | H1 installed |
| H5 | Check against the reference with pass marks set beforehand, as for p8; at most one correction | about 25 minutes | reference from H3 |
| H6 | Owner's release; all 12,726 posts judged and delivered in groups of 500, each with its evidence record, sheets strictly extended as for German | about 30 hours (about 26 with repeats judged once) | owner's yes |
| H7 | Client feedback goes into the lessons; core lessons are offered to German and the other languages | | |

**Sources for the Hungarian notes:**
- the client's own Hungarian guide ("Kategórialeírások AI-hoz", in `docs/evaluation/APL_GUIDE_2026-11-19.md`);
- TEV's yearly reports on antisemitic incidents in Hungary;
- the Kovács–Fischer surveys of antisemitic prejudice (already named by the client);
- the BOND monitoring report on Hungary (Political Capital; not saved yet);
- the IHRA texts in `spot_box/IHRA/`;
- the Holocaust Memorial Center (Budapest), Yad Vashem and USHMM for the history.

Downloads go to the scratchpad first and never overwrite.

**Topics the Hungary notes must explain:**
- the 1920 numerus clausus and the anti-Jewish laws of 1938–41;
- the 1944 deportations and the Arrow Cross terror, and the memory debates about Hungarian responsibility;
- Trianon and the claim that Jews caused it;
- the 1919 Soviet Republic and the "Jewish Bolshevism" myth;
- the Tiszaeszlár blood libel;
- George Soros: criticism of his politics against a Jewish puppet-master story;
- "globalists" and "speculators" in everyday Hungarian political language, which point to Jews only when the
  post shows it. This is a big false-alarm risk, since such words are common in mainstream politics.
- Hungarian denial slang.

**Speed and language risk.** Hungarian text probably needs more model tokens per character than German, and the
model may read Hungarian less well. H4 measures both before any promise is made.

## 6. The other languages

They follow the same steps, H1 to H7. H1 is done once for all.

**Proposed order:**
1. Hungarian.
2. The new German rows: after the re-judge, with the German pack as it is.
3. English and Russian (small, mid-sized cultures to write).
4. Romanian and Spanish (very small).
5. Arabic: script and dialects; first a check of how well the model reads it. The Hungarian protocol already
   asks for Arabic samples to be marked.
6. French: the largest, 8 days of model time.

The owner may reorder.

**Examples of what other culture notes hold:**

| Locale | Examples |
|---|---|
| Romania | the Antonescu regime, the Iron Guard, Transnistria, the 2004 Wiesel Commission findings |
| France | Vichy; Dieudonné's "quenelle" |
| Argentina (in Spanish) | the 1994 AMIA bombing |
| Russia | the "Jewish Bolshevism" and "Zionist occupation" myths |
| English-speaking countries | the "(((echo)))" and "ZOG" codes |
| Arab countries | the Protocols, the Khaybar chant, and how Israel and Jews are merged in political speech |

## 7. Decisions for the owner

1. **Approve the three-layer design and per-language versions** (H1). The live German label stays as it is.
2. **Queue:** Hungarian's sample and run take turns with the German re-judge (recommended), or wait until it ends
   (around 16–17 December).
3. **The Hungarian reference:** ask the client for their human-expert Hungarian categories (recommended), and
   whether a country can be named per file.
4. **Reason language for Hungarian:** English as now (recommended: one language for all reasons; the sheet layout
   does not change), or Hungarian.
5. **Judge repeated texts once:** yes (recommended, about 1.5 days saved), or judge every row.

## 8. Not in this plan

- Word lists of any kind.
- Changing the report layout or the client sheet format.
- Training the model's weights. Learning here means knowledge and instructions, checked per language.
- Committing code (separate decision).

## 9. Owner's decisions and progress (2026-12-10)

- **Decided ("Yes, start Hungarian"):** all five as recommended. Three layers. Languages take turns with the
  German re-judge. Ask the client for the Hungarian reference and the country of each file. Reasons in English.
  Repeated texts judged once (already built).
- **H1 installed in live, 14:04:**
  - language layers with a pinned core and version labels (German unchanged, `p8-9d82fdda60fd`);
  - languages take turns on the model;
  - the Arabic "Primary Key" column is read as the ID;
  - the Hungarian pack `p8-hu1-4414d402caf2` (`tested: false`);
  - 147 tests pass;
  - backup `runs/_archive/before-language-layers-20261210/`.
- **H2 written:** `docs/knowledge/DECISIONS.md`, `LESSONS.md` and `locales/hu-HU.md`; the model's notes
  `checker/languages/hu.language.txt` (178 words) and `checker/cultures/hu-HU.txt` (298 words); status board
  `docs/LANGUAGES.md`.
- **H3 drafted:** `spot_box/check/client/hu_reference-request_2026-12-10/`, a letter in English with a
  Hungarian version. Not sent; the owner sends it.
- **H4 queued:** 150 distinct Hungarian posts (`runs/dev/hu-sample-20261210/`), batch
  `hu-20261210-995a8f7a7f`. It runs after the German group in progress; its results are held, because Hungarian is
  untested.
- **German paused, all Hungarian rows queued (owner, 14:23):** per-language pause; 26 groups of 500.
- **H4 done (14:45):** 8.2 s per post; the model invented meanings of some unknown words. One correction made:
  Hungarian notes hu2 (L9), checked on 39 posts, live from 14:56; the 26 groups run with hu2. H5 (check against
  the client's reference) is still to come and allows one more correction.

