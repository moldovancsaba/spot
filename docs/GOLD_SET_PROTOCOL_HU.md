# Gold-set protocol per locale (owner decisions D1 + client feedback 2026-11-17)

**Key:** a gold standard is identified by **locale = language + country** (e.g. `hu/HU`, `de/DE`).
Languages and countries are managed separately and never mixed in evaluation or training; a pattern verified
in one locale may be *proposed* in another through the pattern-proposal loop, but acceptance is always
per-locale. The TEV check samples (go-live task 07) are the first per-locale measurements and start at
**10 expert-labelled items per locale**, then grow.

**Status:** protocol and tooling ready; **data-blocked** — a Hungarian gold set requires TEV-approved
Hungarian posts and annotation, which this repository must not invent. No Hungarian production claim is
valid before this gate passes.

## Why separate

All current validation (accepted reference, gate, adapter training) is German. Languages never mix in
evaluation or training: intake carries a language tag, a run selects one language's lanes and gold standard
only (SSOT `policy.supported_languages`), and no artifact blends languages.

## Procedure (mirrors the accepted German protocol)

1. **Source.** TEV-approved Hungarian export (the same closed channel as production intake). Posts only;
   no personal data. The approved workbook is the source of truth for texts.
2. **Sample.** Stratified sample from the workbook categories, fixed seed, e.g. 50 per category. Use the
   deterministic sampler: `script/build_gold_sample.py --source <hu-workbook> --out /tmp/hu-gold --seed <seed>`.
   (The sampler's label aliases map workbook labels; extend `ALIAS` for the Hungarian workbook's labels if
   they differ from the German one.)
3. **Double annotation.** Two independent annotators label every sampled row with the TEV seven-category
   scheme (`Anti-Israel`, `Anti-Judaism`, `Holocaust Denial`, `Classical Antisemitism`,
   `Latent Antisemitism` (TEV's newer name for `Structural Antisemitism`, 2026-11-19), `Conspiracy Theories`,
   `Not Antisemitic`), plus an optional secondary category. Rules (updated 2026-12-03 after the client's first
   review; sources in [`REFERENCE_SOURCES.md`](REFERENCE_SOURCES.md)):
   - Follow the IHRA working definition of antisemitism **and its 11 contemporary examples**, taking the overall
     context into account. Criticism of Israel like that of any other country is `Not Antisemitic`.
   - Label what the **author** says or endorses. Reporting, quoting, documenting, condemning or arguing against
     antisemitism is `Not Antisemitic`; decide first at whom the hostility is aimed and whether the author
     endorses or opposes it.
   - Calling Zionism, or the existence of a State of Israel, racist is `Anti-Israel` (IHRA example 7).
   - Comparing Israel or Israelis with the Nazis is `Anti-Israel` (example 10); comparing antisemites, Hamas or
     other haters with the Nazis is condemnation.
   - Denial, distortion and relativization of the Holocaust, as in the IHRA working definition of Holocaust
     denial and distortion, is `Holocaust Denial` and takes priority (open question to TEV, 2026-12-03: are
     trivialising comparisons for unrelated causes Holocaust Denial or not antisemitic in themselves?).
   - Write in the reason which IHRA example decides the label, when one does. Never label by keywords alone.
4. **Adjudication.** Disagreements are resolved by a third reader with a recorded decision and reason.
5. **Acceptance.** Compute inter-annotator kappa and record it. The German reference set the bar at
   kappa 0.827; the Hungarian set must be accepted by the TEV professional owner with the same recorded
   standard. Rows that cannot be adjudicated are excluded with provenance.
6. **Artifact.** `docs/evaluation/goldset_hu_<date>.jsonl` with `sample_id`, `text_sha256`, `label`,
   `secondary_label`, `workbook_label`, `provenance` — post text is **never committed**; it is regenerated
   from the workbook and seed by `script/build_gold_sample.py`.
7. **Gate.** `script/build_training_set.py --reference <hu-goldset> --pipeline-prompt ...` then
   `script/evaluate_adapter.py` and `script/measure_calibration.py` on the Hungarian held-out split — the
   same scripts as German, run against the Hungarian set only.

## The TEV 10-item check sample (go-live task 07, replaces the large-sample bootstrap)

Until a full double-annotated set exists per locale, the acceptance measurement is the TEV check sample:

- expert-labelled positive, negative and edge cases from the actually processed locales;
- Hebrew and Arabic samples marked explicitly;
- fields: `language | country | item id | expected label | reason | labeller`;
- measured with the same scripts (`evaluate_adapter`, `measure_calibration`, `model_bakeoff --language X --country Y`);
- recorded acceptance criteria before launch (task 08): false-flag rate, miss rate, sample sizes, thresholds.

## Done / pending

| Step | State |
|---|---|
| Deterministic sampler | done (language-agnostic; label alias map may need Hungarian entries) |
| Training-set builder, evaluator, calibration, bakeoff | done, language-parameterized (`--language` in bakeoff) |
| Hungarian sample data | **blocked: requires TEV-approved Hungarian posts** |
| Hungarian double annotation + kappa | **blocked on data** |
| Hungarian acceptance gate | **blocked on annotation** |
