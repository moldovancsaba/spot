# Pass mark for prompt p3, written before it was run (2026-11-30)

Same 197 held-out posts, against the AI reference. Old prompt p1: yes/no 85.3, catches 90.2, exact 73.1.
Rejected p2: yes/no 81.7, catches 84.3, exact 69.0.

p3 passes only if: yes/no >= 84.0, catches >= 88.0, exact >= 71.0, quotes not backed <= 3%,
reasons over 400 characters = 0, p90 <= 10 s per row, and no early stop.
Note: this is the third prompt measured on these posts, so a pass is slightly optimistic.
