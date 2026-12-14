"""How well each kind of SPOT answer held up in the language's test, shown beside every result.

The counts come from the language pack. They say where an outside check should look first. They are not the
accuracy of the file in hand: they come from one test against a reference answer set.
"""

from __future__ import annotations

from . import verdict as verdicts

STRONG, MIXED, WEAK = "strong", "mixed", "weak"
NOT_MEASURED, UNSURE = "not measured", "SPOT unsure"
_ORDER = {STRONG: 0, MIXED: 1, WEAK: 2}

STRONG_SHARE = 0.75
WEAK_SHARE = 0.60
# Fewer cases than this are never called strong, however many agreed.
STRONG_MIN_CASES = 20


def level(agreed: int, cases: int) -> str:
    if not cases:
        return NOT_MEASURED
    share = agreed / cases
    if share < WEAK_SHARE:
        return WEAK
    if share >= STRONG_SHARE and cases >= STRONG_MIN_CASES:
        return STRONG
    return MIXED


def doubtful(row) -> bool:
    """A row without their category whose answer SPOT itself cannot stand behind."""
    return row["verdict"] == verdicts.NO_FLAG and bool(row["unsure"] or row["quote_found"] == 0)


def support(table: dict | None, *, verdict: str, dispute_type: str | None, category: str | None,
            measured: bool, in_doubt: bool = False) -> tuple[str, str]:
    """(strong / mixed / weak / not measured / SPOT unsure, the test counts behind it).

    `measured` is False when the result did not come from the tested model, prompt and settings.
    """
    if verdict == verdicts.NOT_ASSESSED or not category:
        return "", ""
    if verdict == verdicts.UNSURE or in_doubt:
        return UNSURE, "SPOT was not sure of this row, so no test figure applies."
    if not table or not measured:
        return NOT_MEASURED, "No test figures for this language, model and prompt version."

    key = verdicts.CONFIRM if verdict == verdicts.CONFIRM else dispute_type
    parts: list[tuple[str, str]] = []
    decision = table.get("decisions", {}).get(key) if key else None
    if decision:
        kind = "agreements" if key == verdicts.CONFIRM else "disputes"
        parts.append((level(*decision), f"{decision[0]} of {decision[1]} {kind} of this type"))
    ours = table.get("categories", {}).get(category)
    if ours:
        parts.append((level(*ours), f"{ours[0]} of {ours[1]} posts where SPOT chose {category}"))
    measured_parts = [p for p in parts if p[0] in _ORDER]
    if not measured_parts:
        return NOT_MEASURED, "The test had no case of this kind."
    # the weaker of the two decides: a good decision type does not rescue a category SPOT often gets wrong
    worst = max((p[0] for p in measured_parts), key=_ORDER.__getitem__)
    evidence = "Test reference agreed with SPOT on " + "; and on ".join(text for _, text in measured_parts) + "."
    if verdict == verdicts.NO_FLAG and table.get("decisions"):
        evidence += " All test posts had a category from the other system; this row has none."
    return worst, evidence
