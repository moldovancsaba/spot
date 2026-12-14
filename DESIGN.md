# {spot} Design

Current design, since 2026-12-01. The old pipeline's design is in
[`docs/retired-0.5.2/DESIGN.md`](docs/retired-0.5.2/DESIGN.md).

## Product intent

Check another system's antisemitism flags and explain each decision, so that others can judge whether that
system works and what to watch. {spot} is not the final gate. It is fully humanless: it never takes direct
human feedback; returned analysis will be used to retrain it from time to time.

## Decisions and their reasons

| Decision | Why |
|---|---|
| One model, one call per post | the old three-lane pipeline made about 6 calls per row, was slower than 20 s and did worse on the reference (evidence §2) |
| The model never sees the incoming flag, keywords or link | so agreement means something; a test checks the flag is not in the prompt |
| Code, not the model, compares and sets the verdict | traceable and testable |
| A quote must come from the post | an unbacked quote turns the row into "unsure"; only exact text, joined passages, slight spelling (replaced by the post's words) and a copied LinkedIn label are accepted; negations and numbers never change |
| The model's long reason is kept as its thinking; a second call shortens it for delivery | asking for a short reason made it judge worse |
| `top_k=1` and a cache reset before each post | repeatability; variation is reduced, not removed |
| Append-only results and rounds | multi-round work with a full evidence trail |
| Automatic checks hold bad batches; the same limits stop a round early | there is no human gate inside |
| Pause after two bad batches or five program errors | errors must not stack up |
| A pause is a file | the old pause was lost at reboot |
| Only the tested model, prompt and settings are delivered | an update cannot ship on an old test |
| Test support shown on each row | tells others where to look first; the weaker of "kind of decision" and "category" decides; never presented as accuracy |
| Rows without their category are checked too, after the others | SPOT's own category may show what their system has no label for; they are never counted in agreement or dispute rates, and the mix check compares only like with like |
| Large sheets in batches of 500, shown as one job | results arrive about every hour; a pause or a new sheet waits at most one batch; the app still shows the whole sheet |
| The worker is separate from the app | closing or quitting the app can never stop or freeze processing |
| No human decision controls in the app | humanless; the automatic checks replace sign-off |

## What was removed from the app, and why

The original app's pages, layout, cards, trend lines, Live Run bar, menu and appearance setting are kept.
Removed because they belong to the retired pipeline or to human review: saving a human case decision,
sign-off, reviewer identity and access code, human and AI threat PDFs, run start with a review mode,
choosing the watch folders (they are fixed under the box folder), and deleting runs. The old source is in git
at `13d6b2e`.

## Open design questions

Learning from returned analysis (format unknown); more languages (each needs its own test); reply context;
whether a second, different model would help (not tested); the cause of swapping.

## Security

Local inference only; the model address must be loopback. Client text stays in git-ignored folders; logs hold
no post text. No result file is sent anywhere by {spot}.
