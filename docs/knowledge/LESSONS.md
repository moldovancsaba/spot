# Lessons: what checks and feedback taught us, and where each one lives

A lesson has a **layer** (core, language or country; see `docs/LANGUAGES_PLAN_2026-12-10.md`) and a **status per
language**: *proposed* (written, not yet checked there), *accepted* (checked and released there), or *rejected*.
A lesson accepted in one language is only *proposed* in another until that language's own check passes.

| ID | Lesson | Layer | de | hu | Evidence |
|---|---|---|---|---|---|
| L9 | The model invents meanings for words it does not know (a nickname read as a slur, an abbreviation read as a code for Jews, a place name with a Hungarian ending read as gas) and then calls the post antisemitic. Tell it to say so and be unsure instead. | language (hu2); a core candidate for every language | not tested | accepted (hu2, 39-post check) | H4 sample, `runs/dev/hu2-check-20261210/` |
| L8 | Telling the model to assume Israel is meant when a post does not name it overreaches: six earlier-feedback posts became antisemitic. | core | rejected | rejected | p8 draft 2, `runs/dev/p8-check-20261210/` |
| L7 | Read every claim about Israel or Jews, also by allusion; hostility towards Israel counts even when the post mainly attacks someone else (p7 missed item 2397). | core | accepted (p8) | proposed | p8 check, 120 posts |
| L6 | The client's German categories are AI-made: of 18 "misses" p8 kept clean, about 9 to 11 look right by {spot}'s reasons. Agreement with them is a guide, not proof. | evaluation | accepted | n/a (human reference asked) | p8 check |
| L5 | Conspiracy Theories need Jewish plotters shown in the post; a conspiracy without Jews is not Latent either (item 761). | core | accepted (p6) | proposed | p6/p7 checks |
| L4 | Holocaust Denial is only about the Holocaust; defending Israel against the genocide charge, or describing earlier persecution, is not denial (item 1078). | core | accepted (p7) | proposed | p7 check |
| L3 | Decide the author's stance before the category: condemning antisemites with a Nazi comparison is not antisemitic (item 108). | core | accepted (p6) | proposed | first feedback |
| L2 | Copies of one campaign post can trip "stock reason" and early checks; count distinct posts, and start early checks after 50 rows. | operations | accepted | accepted | 2026-12-03, 2026-12-10 |
| L1 | In Hungarian political speech "globalists", "speculators" and "the Soros network" are common and usually do not mean Jews: a false-alarm risk. | country (hu-HU) | n/a | proposed (hu1) | to be measured in H4/H5 |
