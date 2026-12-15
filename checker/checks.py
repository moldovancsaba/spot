"""Automatic batch checks. They stand where a human spot-check would, and a failing batch is held back."""

from __future__ import annotations

import json
import re
from collections import Counter

from .config import PACKAGE
from .prompt import load_language
from .store import Store
from .taxonomy import CATEGORIES
from . import verdict as verdicts

LINK = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)


def same_post(text: str | None) -> str:
    """The message of a post, for the repeated-reason check: copies of one message that differ only in their links,
    spacing or capital letters are one post, so they may honestly get the same reason (2026-12-03: six copies of one
    campaign post with different links stopped a round)."""
    return " ".join(LINK.sub(" ", text or "").lower().split())


def load_gates() -> dict:
    return json.loads((PACKAGE / "gates.json").read_text(encoding="utf-8"))


# Sheets with the other system's category and sheets without one hold different mixes of posts, so each kind
# is only compared with an earlier accepted batch of its own kind.
WITH_CATEGORY, WITHOUT_CATEGORY = "with_category", "without_category"


def batch_kind(store: Store, batch_id: str) -> str:
    total, blank = store.db.execute("SELECT COUNT(*), SUM(flag_status='blank') FROM rows WHERE batch_id=?",
                                    (batch_id,)).fetchone()
    return WITHOUT_CATEGORY if total and (blank or 0) * 2 > total else WITH_CATEGORY


def claims_nothing(row) -> bool:
    """SPOT was not sure. Without their category the verdict is "no_flag", so the answer itself is looked at."""
    if row["verdict"] == verdicts.UNSURE:
        return True
    return row["verdict"] == verdicts.NO_FLAG and bool(row["unsure"] or not row["quote_found"])


def _check(name: str, ok: bool | None, detail: str) -> dict:
    status = "skipped" if ok is None else ("pass" if ok else "fail")
    return {"name": name, "status": status, "detail": detail}


def matches_test(tested: dict | None, model: str, digest: str, prompt_version: str, options: dict) -> bool:
    if not tested:
        return False
    return (model == tested["model"] and digest == tested["digest"]
            and prompt_version == tested["prompt_version"]
            and all(options.get(k) == v for k, v in tested["options"].items()))


def evaluate(store: Store, round_id: str, gates: dict | None = None) -> dict:
    """Judge what would be delivered after this round: the newest result of every row up to it."""
    gates = gates or load_gates()
    round_row = store.round(round_id)
    batch = store.batch(round_row["batch_id"])
    language = load_language(batch["language"])
    latest = store.latest_results(batch["batch_id"], up_to_round=round_row["round_no"])
    texts = {r["row_no"]: r["text"] for r in store.rows(batch["batch_id"])}
    total = batch["row_count"]
    counts = store.task_counts(round_id)
    results = []

    results.append(_check("round_finished", counts["pending"] == 0 and round_row["status"] == "complete",
                          f"pending {counts['pending']}, failed {counts['failed']}, status {round_row['status']}"))

    missing = total - len(latest)
    failed = counts["failed"]
    worst = max(missing / total, failed / max(sum(counts.values()), 1))
    results.append(_check("every_row_answered", worst <= gates["max_missing_share"],
                          f"{missing} rows without any result, {failed} failed in this round"))

    not_assessed = sum(r["verdict"] == verdicts.NOT_ASSESSED for r in latest.values())
    results.append(_check("few_unassessable_rows", not_assessed / total <= gates["max_not_assessed_share"],
                          f"{not_assessed} of {total} could not be assessed (empty, too long or unreadable)"))

    assessed = [r for r in latest.values() if r["category"] is not None]
    n = len(assessed)
    enough = n >= gates["min_rows_for_share_checks"]
    few = f"only {n} assessed rows"

    # Count quote_found per distinct post so repeated copies of one post do not multiply a single quote mismatch.
    by_post_quote = {same_post(texts[r["row_no"]]): bool(r["quote_found"]) for r in assessed}
    distinct_n = len(by_post_quote)
    not_found = sum(not ok for ok in by_post_quote.values())
    results.append(_check("quotes_come_from_the_post",
                          (not_found / distinct_n <= gates["max_quote_not_found_share"])
                          if distinct_n >= gates["min_rows_for_share_checks"] else None,
                          f"{not_found} of {distinct_n} distinct posts had quotes not found"
                          if distinct_n >= gates["min_rows_for_share_checks"] else few))

    long_reasons = sum(len(r["reason"] or "") > gates["max_reason_chars"] for r in assessed)
    results.append(_check("reasons_are_concise",
                          (long_reasons / n <= gates["max_long_reason_share"]) if enough else None,
                          f"{long_reasons} of {n} reasons over {gates['max_reason_chars']} characters"
                          if enough else few))

    # One reason per distinct post, so honest repeats of the same post do not count against the model.
    by_text = {same_post(texts[r["row_no"]]): " ".join((r["reason"] or "").split()).lower() for r in assessed}
    reasons = Counter(by_text.values())
    top = reasons.most_common(1)[0][1] if reasons else 0
    limit = max(gates["repeated_reason_floor"], int(gates["max_repeated_reason_share"] * len(by_text)))
    results.append(_check("reasons_are_not_stock_text", top <= limit,
                          f"most repeated reason used for {top} different posts (limit {limit})"))

    unsure = sum(claims_nothing(r) for r in assessed)
    results.append(_check("unsure_not_excessive",
                          (unsure / n <= gates["max_unsure_share"]) if enough else None,
                          f"{unsure} of {n} unsure" if enough else few))

    shares = {c: (sum(r["category"] == c for r in assessed) / n if n else 0.0) for c in CATEGORIES}
    over = {c: shares[c] for c, cap in gates["max_category_share"].items() if shares[c] > cap}
    results.append(_check("no_category_flood", (not over) if enough else None,
                          ("over its limit: " + ", ".join(f"{c} {v:.0%}" for c, v in over.items()))
                          if over else ("within limits" if enough else few)))

    kind = batch_kind(store, batch["batch_id"])
    baseline = store.last_passed_report(batch["language"], batch["batch_id"], kind, round_row["prompt_version"])
    base_shares = (baseline or {}).get("category_shares")
    base_enough = base_shares and (baseline or {}).get("assessed_rows", 0) >= gates["min_rows_for_share_checks"]
    if enough and base_enough:
        moved = {c: shares[c] - base_shares.get(c, 0.0) for c in CATEGORIES}
        worst_c = max(moved, key=lambda c: abs(moved[c]))
        results.append(_check("categories_close_to_last_accepted_batch",
                              abs(moved[worst_c]) <= gates["max_category_shift"],
                              f"largest change: {worst_c} {moved[worst_c]:+.0%} against {baseline['batch_id']}"))
    else:
        results.append(_check("categories_close_to_last_accepted_batch", None,
                              "no earlier accepted batch of this language, kind and instruction version to compare with"
                              if enough else few))

    results.append(_check("language_tested", language.tested,
                          language.evidence if language.tested else f"'{language.code}' has not been tested yet"))

    # An updated model or an edited prompt must not be sent out on the strength of an older test.
    delivered_by = {(r["model"], r["model_digest"], r["prompt_version"], r["options_json"])
                    for r in store.db.execute(
                        "SELECT DISTINCT o.model, o.model_digest, o.prompt_version, o.options_json "
                        "FROM results r JOIN rounds o USING(round_id) WHERE r.batch_id=? AND o.round_no<=? "
                        "AND r.category IS NOT NULL", (batch["batch_id"], round_row["round_no"]))}
    untested = sorted({f"{name} {digest[:12]} {version}" for name, digest, version, options in delivered_by
                       if not language.delivery_allowed(name, digest, version, json.loads(options))})
    results.append(_check("model_and_prompt_are_the_tested_ones", not untested,
                          "all results come from a tested, or owner-released, model, prompt and settings"
                          if not untested
                          else "untested: " + "; ".join(untested)))

    warnings = json.loads(batch["warnings_json"])
    has_flags = "NO_FLAG_COLUMN" not in warnings
    results.append(_check("their_flag_column_present", has_flags or not gates["require_flag_column"],
                          "found" if has_flags else "the sheet has no recognised flag column"))

    return {
        "batch_id": batch["batch_id"], "round_id": round_id, "round_no": round_row["round_no"], "kind": kind,
        "source_name": batch["source_name"], "language": batch["language"], "rows": total,
        "assessed_rows": n, "model": round_row["model"], "model_digest": round_row["model_digest"],
        "prompt_version": round_row["prompt_version"], "intake_warnings": warnings,
        "verdicts": dict(Counter(r["verdict"] for r in latest.values())),
        "dispute_types": dict(Counter(r["dispute_type"] for r in latest.values() if r["dispute_type"])),
        "category_shares": shares, "reused_answers": sum(r["reused"] for r in latest.values()),
        "checks": results,
        "passed": all(c["status"] != "fail" for c in results),
    }


def running_problems(store: Store, round_id: str, gates: dict | None = None) -> list[str]:
    """Problems already visible in a round that is still running. Empty means keep going."""
    gates = gates or load_gates()
    rows = store.db.execute(
        "SELECT r.category, r.verdict, r.unsure, r.quote_found, r.reason, w.text FROM results r "
        "JOIN rows w ON w.batch_id=r.batch_id AND w.row_no=r.row_no WHERE r.round_id=?",
        (round_id,)).fetchall()
    tasks = store.db.execute(
        "SELECT SUM(status='failed') failed, SUM(attempts>0) retried, SUM(status!='pending' OR attempts>0) tried "
        "FROM tasks WHERE round_id=?", (round_id,)).fetchone()
    tried = tasks["tried"] or 0
    if tried < gates["early_check_min_rows"]:
        return []
    floor = gates["early_check_min_count"]
    problems = []

    def over(count: int, total: int, limit: float, what: str) -> None:
        if total and count >= floor and count / total > limit:
            problems.append(f"{what}: {count} of {total} ({count / total:.0%}, limit {limit:.0%})")

    assessed = [r for r in rows if r["category"] is not None]
    n = len(assessed)
    by_post_quote = {same_post(r["text"]): bool(r["quote_found"]) for r in assessed}
    over(sum(not ok for ok in by_post_quote.values()), len(by_post_quote), gates["max_quote_not_found_share"],
         "quotes not found in the post")
    over(sum(claims_nothing(r) for r in assessed), n, gates["max_unsure_share"], "unsure")
    over(sum(len(r["reason"] or "") > gates["max_reason_chars"] for r in assessed), n,
         gates["max_long_reason_share"], "rambling reasons")
    over(tasks["failed"] or 0, tried, gates["max_missing_share"], "rows failed")
    over(tasks["retried"] or 0, tried, gates["max_retry_share"], "rows needing a retry")
    for category, cap in gates["max_category_share"].items():
        over(sum(r["category"] == category for r in assessed), n, cap, f"category {category}")
    by_text = {same_post(r["text"]): " ".join((r["reason"] or "").split()).lower() for r in assessed}
    if by_text:
        top = Counter(by_text.values()).most_common(1)[0][1]
        limit = max(gates["repeated_reason_floor"], int(gates["max_repeated_reason_share"] * len(by_text)))
        if top > limit:
            problems.append(f"the same reason used for {top} different posts (limit {limit})")
    return problems


def add_check(report: dict, name: str, ok: bool, detail: str) -> None:
    report["checks"].append(_check(name, ok, detail))
    report["passed"] = all(c["status"] != "fail" for c in report["checks"])


# Plain words for a failed check, for people. A hold of the first kind waits for the owner: a language or an
# instruction version not released yet, or a sheet without the sender's categories. Every other hold is a fault.
RELEASE_CHECKS = frozenset({"language_tested", "model_and_prompt_are_the_tested_ones", "their_flag_column_present"})
HELD_REASONS = {
    "round_finished": "the group was not finished",
    "every_row_answered": "too many rows have no result",
    "few_unassessable_rows": "too many rows could not be assessed",
    "quotes_come_from_the_post": "too many quotations are not in the post",
    "reasons_are_concise": "explanations are too long",
    "reasons_are_not_stock_text": "too many repeated stock explanations",
    "unsure_not_excessive": "too many unsure answers",
    "no_category_flood": "one category floods the group",
    "categories_close_to_last_accepted_batch": "the category mix is far from the last accepted group",
    "language_tested": "the language is not released yet",
    "model_and_prompt_are_the_tested_ones": "this version of the instructions is not released yet",
    "their_flag_column_present": "the sheet has no category column from the sender",
    "original_columns_unchanged": "the sender's columns changed",
    "model_registered": "a result's model is not in the model register",
    "client_file_verified": "the client file failed its own check",
}
# details that name models or versions stay in the evidence, not in the plain reason
_NO_DETAIL = RELEASE_CHECKS | {"model_registered"}


def held_reasons(results: list[dict]) -> tuple[list[str], str | None]:
    """The failed checks in plain words, and whether the hold waits for the owner ("release") or is a fault."""
    failed = [c for c in results if c["status"] == "fail"]
    if not failed:
        return [], None
    reasons = []
    for check in failed:
        text = HELD_REASONS.get(check["name"], check["name"].replace("_", " "))
        if check["name"] not in _NO_DETAIL and check.get("detail"):
            text += f" ({check['detail']})"
        reasons.append(text)
    return reasons, "release" if all(c["name"] in RELEASE_CHECKS for c in failed) else "fault"
