# 100-row pilot, 2026-11-30, 23:12 to 23:25

100 random rows that carry the incoming flag, none used to find or fix earlier problems. Version
p4-788a9ce0de66, `qwen3.8:27b`. Output held (version not yet marked tested).

- Complete 100/100, no retries, no early stop, database intact, their columns unchanged.
- Verdicts: confirm 52, dispute 41, unsure 7.
  - Their flag antisemitic (53): confirm 14, dispute 37, unsure 2. We call clean 32 of the disputes
    (30 of them flagged Anti-Israel). Who is right is not known; outside analysis has to say.
  - Their flag clean (47): confirm 38, dispute 4, unsure 5.
- Seconds per row: mean 8.0, median 6.9, p90 11.8, max 29.0; 12 over 10 s. The 8 rows needing the second
  call: median 24.1 s (long first reasoning, even on short posts). The other 92: median 6.6, p90 8.7.
- Quotes not backed 0/100 (8 replaced by the post's own text, 2 joined passages). All reasons distinct,
  longest 544 characters.
- Memory: model 23-24 GB throughout. Written to swap 168 MB in one burst around minute 8, otherwise
  nothing; read back 49 MB; swap in use 1.20 -> 1.31 GB. The no-swap requirement is not met.
- Found by audit, not by the checks: 8 complete reasons were wrongly noted "cut at length limit". Fixed;
  round 2 re-judged the saved answers with no model calls, identical except that note.
- At this mean: 32,581 flagged rows about 3.0 days; all 62,024 about 5.7 days.
