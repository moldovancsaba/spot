# Pass mark for p4, written before it was run (2026-11-30)

Posts: every held-out post whose p1 reason was over 400 or quote over 300 characters, plus 20 others
chosen at random. p4 keeps p1's judging prompt, so its judgements should match p1 apart from the
repeat noise already measured (92.8% same category between two runs).

Passes only if: same category as the p1 run on >= 90%; no delivered reason over 400 characters;
quotes not backed <= 5%; no failed rows; estimated p90 over all 197 posts <= 10 s (new times for the
re-run posts, p1 times for the rest); no early stop.

Attempt 1 stopped after about 20 rows: one shortened reason was 471 characters. Fix: a second
shortening pass, and the row fails if still over 400. The pass mark above is unchanged.

Attempt 2 stopped after about 25 rows: one row failed because its shortened reason stayed over 400
characters twice (it listed every ruled-out test). Fix: the shortening step asks for 35 words and no
ruled-out tests. Judging prompt unchanged. The pass mark is unchanged.
