"""The training loop as data and commands (UI review 2026-12-11, steps 5.3-5.6).

- 5.3 Pass marks as data (`log_marks`), automatic pass/fail computation (`decide`), and per-language noise
  (`set_noise`, `get_noise`).
- 5.4 Candidate creation and versioned editing (`candidate_new`, `candidate_edit`, `candidate_drop`,
  `candidate_state`): live notes are never modified directly.
- 5.5 One-click candidate test (`start_test`) that builds a test sheet from stored reference rows, logs pass
  marks first, queues candidate + fresh live held-out rounds, and auto-scores + decides when they finish
  (`on_test_round_done`, `settle_test_plans`).
- 5.6 Passing-decision lookup for gated promotion (`passing_decision`).

Nothing here exposes client post text in logs or command text output.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import math
import os
import re
import statistics
import time
from pathlib import Path

from openpyxl import Workbook

from . import feedback, jobs, prompt
from .config import Settings
from .prompt import UnknownLanguage, layer_fingerprints, load_language
from .store import Store
from .taxonomy import CLEAN

PLANS_FILE = "TRAINING_TESTS.json"
LABEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$")
PARTS = ("practice", "held_out", "all")
OPS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "==": lambda a, b: a == b,
}
METRICS = (
    "sure", "judged", "agree", "agree_rate", "errors", "false_alarms", "false_alarm_rate",
    "misses", "miss_rate", "both_antisemitic", "wrong_category", "mean_seconds", "failed",
    "unsure", "unsure_share",
)


# ---- 5.3: per-language noise ----

def set_noise(store: Store, language: str, changed: int, total: int, *, by: str, note: str = "") -> dict:
    """Record the measured run-to-run noise of a language (posts that changed between two runs). Logged."""
    load_language(language)
    if total <= 0 or changed < 0 or changed > total:
        raise ValueError("noise requires 0 <= changed <= total and total > 0")
    rate = round(changed / total, 4)
    details = {"changed": changed, "total": total, "rate": rate, "note": note.strip()}
    summary = f"{language} noise measured: {changed} of {total} posts ({rate * 100:.1f}%) changed between repeat runs"
    if details["note"]:
        summary += f" ({details['note']})"
    jid = store.journal_add("noise", summary, by=by, language=language, details=details)
    return {"journal": jid, "language": language, **details}


def get_noise(store: Store, language: str) -> dict | None:
    """Latest recorded run-to-run noise for a language, or None if not measured yet."""
    row = store.db.execute(
        "SELECT id, at, by, details_json FROM journal WHERE kind='noise' AND language=? ORDER BY id DESC LIMIT 1",
        (language,)).fetchone()
    if row is None:
        return None
    details = json.loads(row["details_json"] or "{}")
    return {"journal": row["id"], "at": row["at"], "by": row["by"],
            "changed": details.get("changed", 0), "total": details.get("total", 0),
            "rate": details.get("rate", 0.0), "note": details.get("note", "")}


# ---- 5.3: figures, pass marks as data, decide ----

def round_figures(store: Store, round_ids: list[str], reference: str) -> dict:
    """Compute score figures across one or more rounds against a reference set, without mutating the journal."""
    labels = store.reference(reference)
    answers = {}
    failed_total = 0
    for rid in round_ids:
        store.round(rid)  # verify exists
        counts = store.task_counts(rid)
        failed_total += counts["failed"]
        for r in store.db.execute(
                "SELECT w.item_id, r.category, r.unsure, r.seconds, r.reused, r.created_at FROM results r "
                "JOIN rows w ON w.batch_id=r.batch_id AND w.row_no=r.row_no WHERE r.round_id=?", (rid,)):
            item = str(r["item_id"]).strip()
            if item not in answers or r["created_at"] >= answers[item]["created_at"]:
                answers[item] = r

    figures: dict[str, dict] = {}
    for part in ("practice", "held_out", "all"):
        ids = [i for i, x in labels.items() if part in ("all", x["part"]) and i in answers and answers[i]["category"]]
        sure = [i for i in ids if not labels[i]["unsure"]]
        false_alarms = [i for i in sure if labels[i]["category"] == CLEAN and answers[i]["category"] != CLEAN]
        misses = [i for i in sure if labels[i]["category"] != CLEAN and answers[i]["category"] == CLEAN]
        both = [i for i in sure if labels[i]["category"] != CLEAN and answers[i]["category"] != CLEAN]
        wrong = [i for i in both if answers[i]["category"] != labels[i]["category"]
                 and answers[i]["category"] not in json.loads(labels[i]["also_json"])]
        seconds = [answers[i]["seconds"] for i in ids if answers[i]["seconds"] and not answers[i]["reused"]]
        ref_pos = sum(labels[i]["category"] != CLEAN for i in sure)
        ref_clean = len(sure) - ref_pos
        agree = len(sure) - len(false_alarms) - len(misses)
        errors = len(false_alarms) + len(misses)
        unsure_n = sum(bool(answers[i]["unsure"]) for i in ids)
        figures[part] = {
            "judged": len(ids),
            "sure": len(sure),
            "agree": agree,
            "agree_rate": round(agree / len(sure), 4) if sure else None,
            "errors": errors,
            "false_alarms": len(false_alarms),
            "false_alarm_rate": round(len(false_alarms) / ref_clean, 4) if ref_clean else None,
            "misses": len(misses),
            "miss_rate": round(len(misses) / ref_pos, 4) if ref_pos else None,
            "both_antisemitic": len(both),
            "wrong_category": len(wrong),
            "reference_antisemitic": ref_pos,
            "reference_clean": ref_clean,
            "mean_seconds": round(statistics.mean(seconds), 1) if seconds else None,
            "failed": failed_total if part == "all" else 0,
            "unsure": unsure_n,
            "unsure_share": round(unsure_n / len(ids), 4) if ids else None,
        }
    return figures


def validate_rules(rules: list[dict]) -> list[dict]:
    """Validate and normalize a list of structured pass-mark rules."""
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules must be a non-empty list")
    cleaned = []
    for idx, raw in enumerate(rules, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"rule {idx} must be an object")
        part = raw.get("part")
        metric = raw.get("metric")
        op = raw.get("op")
        if part not in PARTS:
            raise ValueError(f"rule {idx}: part must be one of {PARTS}")
        if metric not in METRICS:
            raise ValueError(f"rule {idx}: unknown metric '{metric}'")
        if op not in OPS:
            raise ValueError(f"rule {idx}: op must be one of {tuple(OPS)}")
        compare = raw.get("compare")
        if compare == "baseline":
            delta = float(raw.get("delta", 0))
            item = {"id": str(raw.get("id") or idx), "label": str(raw.get("label") or f"{part} {metric}"),
                    "part": part, "metric": metric, "op": op, "compare": "baseline", "delta": delta}
        elif "target" in raw:
            item = {"id": str(raw.get("id") or idx), "label": str(raw.get("label") or f"{part} {metric}"),
                    "part": part, "metric": metric, "op": op, "target": float(raw["target"])}
        else:
            raise ValueError(f"rule {idx}: specify either 'target' or 'compare': 'baseline'")
        if "min_sure" in raw and raw["min_sure"] is not None:
            item["min_sure"] = int(raw["min_sure"])
        cleaned.append(item)
    return cleaned


def default_rules(noise: dict | None, *, has_held_out: bool, has_practice: bool,
                  has_held_out_baseline: bool, has_practice_baseline: bool,
                  held_out_sure: int = 0, practice_sure: int = 0) -> list[dict]:
    """Build sensible default pass marks using the language's recorded noise level."""
    rate = float(noise["rate"]) if noise and noise.get("rate") is not None else 0.024
    held_margin = max(1, round(held_out_sure * rate)) if held_out_sure else 1
    if practice_sure >= 40:
        practice_gain = max(3, math.ceil(practice_sure * rate) + 1)
    elif practice_sure >= 10:
        practice_gain = max(1, math.ceil(practice_sure * rate))
    else:
        practice_gain = 1
    rules: list[dict] = []
    n = 1

    def add(**kwargs):
        nonlocal n
        rules.append({"id": str(n), **kwargs})
        n += 1

    if has_held_out and has_held_out_baseline:
        add(label=f"Held-out agreement vs live (within {held_margin} noise margin)",
            part="held_out", metric="agree", op=">=", compare="baseline", delta=-held_margin)
        add(label=f"Held-out misses vs live (at most +{held_margin})",
            part="held_out", metric="misses", op="<=", compare="baseline", delta=held_margin)
        add(label="Held-out wrong category vs live (at most +1)",
            part="held_out", metric="wrong_category", op="<=", compare="baseline", delta=1)
    elif has_held_out:
        add(label="Held-out agreement at least 85%",
            part="held_out", metric="agree_rate", op=">=", target=0.85)
        add(label="Held-out false alarms at most 15%",
            part="held_out", metric="false_alarm_rate", op="<=", target=0.15)
        add(label="Held-out misses at most 15%",
            part="held_out", metric="miss_rate", op="<=", target=0.15)
    if has_practice and has_practice_baseline:
        add(label=f"Practice errors reduced by at least {practice_gain} (above noise)",
            part="practice", metric="errors", op="<=", compare="baseline", delta=-practice_gain)
        add(label="Practice misses vs live (at most +1)",
            part="practice", metric="misses", op="<=", compare="baseline", delta=1)
    add(label="Speed under 10 s per post", part="all", metric="mean_seconds", op="<=", target=10.0)
    add(label="No failed rows", part="all", metric="failed", op="<=", target=0)
    return validate_rules(rules)


def log_marks(store: Store, *, language: str, candidate_version: str, reference: str, rules: list[dict],
              by: str, baseline_rounds: list[str] | tuple[str, ...] = (), note: str = "") -> dict:
    """Record structured pass marks in the training log before a candidate's decision."""
    load_language(language)
    store.reference(reference)
    cleaned = validate_rules(rules)
    for rid in baseline_rounds:
        store.round(rid)
    noise = get_noise(store, language)
    existing = store.db.execute(
        "SELECT COUNT(*) FROM rounds o JOIN batches b USING(batch_id) "
        "WHERE b.language=? AND o.prompt_version=? AND o.status='complete'",
        (language, candidate_version)).fetchone()[0]
    before_results = existing == 0
    details = {
        "structured": True,
        "reference": reference,
        "candidate": candidate_version,
        "baseline_rounds": list(baseline_rounds),
        "rules": cleaned,
        "noise": noise,
        "before_results": before_results,
        "note": note.strip(),
    }
    summary = (f"Pass marks for {candidate_version} against '{reference}': {len(cleaned)} rules"
               + ("" if before_results else " (note: candidate already had completed rounds)")
               + (f" — {details['note']}" if details["note"] else ""))
    jid = store.journal_add("pass_marks", summary, by=by, language=language, version=candidate_version,
                            details=details)
    return {"journal": jid, "language": language, **details}


def _find_marks_entry(store: Store, marks_journal: int | None, candidate_version: str | None,
                      reference: str | None) -> dict | None:
    if marks_journal is not None:
        row = store.db.execute("SELECT * FROM journal WHERE id=? AND kind='pass_marks'", (marks_journal,)).fetchone()
        if row is None:
            raise KeyError(f"No pass_marks journal entry {marks_journal}")
        details = json.loads(row["details_json"] or "{}")
        if not details.get("structured") or not details.get("rules"):
            raise ValueError(f"Journal entry {marks_journal} is free-text pass marks, not structured rules")
        return {"id": row["id"], "at": row["at"], "by": row["by"], "language": row["language"],
                "version": row["version"], **details}
    for row in store.db.execute("SELECT * FROM journal WHERE kind='pass_marks' ORDER BY id DESC"):
        details = json.loads(row["details_json"] or "{}")
        if not details.get("structured") or not details.get("rules"):
            continue
        if candidate_version and details.get("candidate") != candidate_version:
            continue
        if reference and details.get("reference") != reference:
            continue
        return {"id": row["id"], "at": row["at"], "by": row["by"], "language": row["language"],
                "version": row["version"], **details}
    return None


def _fmt_num(val) -> str:
    if val is None:
        return "none"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return f"{val:.4g}" if isinstance(val, float) else str(val)


def evaluate_rules(rules: list[dict], cand_figs: dict, base_figs: dict | None) -> list[dict]:
    """Evaluate every structured rule against candidate and optional baseline figures."""
    results = []
    for rule in validate_rules(rules):
        part = rule["part"]
        metric = rule["metric"]
        op = rule["op"]
        actual = cand_figs.get(part, {}).get(metric)
        sure_n = cand_figs.get(part, {}).get("sure", 0)
        baseline_val = None
        if rule.get("compare") == "baseline":
            if base_figs is None:
                results.append({**rule, "passed": False, "actual": actual, "baseline": None, "expected": None,
                                "detail": "no baseline round provided"})
                continue
            baseline_val = base_figs.get(part, {}).get(metric)
            if baseline_val is None or actual is None:
                results.append({**rule, "passed": False, "actual": actual, "baseline": baseline_val, "expected": None,
                                "detail": f"missing value (actual {_fmt_num(actual)}, baseline {_fmt_num(baseline_val)})"})
                continue
            expected = round(baseline_val + rule["delta"], 4)
            ok = OPS[op](actual, expected)
            detail = (f"{_fmt_num(actual)} vs {_fmt_num(baseline_val)} "
                      f"(limit {op} {_fmt_num(expected)})")
        else:
            expected = rule["target"]
            if actual is None:
                results.append({**rule, "passed": False, "actual": None, "baseline": None, "expected": expected,
                                "detail": f"no value (limit {op} {_fmt_num(expected)})"})
                continue
            ok = OPS[op](actual, expected)
            detail = f"{_fmt_num(actual)} {op} {_fmt_num(expected)}"
        if ok and rule.get("min_sure") and sure_n < rule["min_sure"]:
            ok = False
            detail += f"; only {sure_n} sure posts (need {rule['min_sure']})"
        results.append({**rule, "passed": bool(ok), "actual": actual, "baseline": baseline_val,
                        "expected": expected, "detail": detail})
    return results


def decide(store: Store, *, marks_journal: int | None = None, candidate_rounds: list[str] | None = None,
           baseline_rounds: list[str] | None = None, reference: str | None = None,
           rules: list[dict] | None = None, by: str = "owner", dry_run: bool = False,
           allow_seen: bool = False) -> dict:
    """Compute pass/fail per mark from test rounds and log a structured decision."""
    cand_rounds = list(candidate_rounds or [])
    cand_version = None
    language = None
    if cand_rounds:
        first = store.round(cand_rounds[0])
        cand_version = first["prompt_version"]
        language = store.batch(first["batch_id"])["language"]
        for rid in cand_rounds[1:]:
            r = store.round(rid)
            if r["prompt_version"] != cand_version:
                raise ValueError(f"candidate rounds mix versions: {cand_version} and {r['prompt_version']}")

    marks = None
    if rules is None:
        marks = _find_marks_entry(store, marks_journal, cand_version, reference)
        if marks is None:
            raise KeyError("No structured pass_marks entry found; run 'marks' first or pass --rules")
        rules = marks["rules"]
        reference = reference or marks["reference"]
        cand_version = cand_version or marks["candidate"]
        language = language or marks["language"]
        if baseline_rounds is None:
            baseline_rounds = list(marks.get("baseline_rounds") or [])
    else:
        rules = validate_rules(rules)
        if not reference:
            raise ValueError("--reference is required when passing --rules directly")
        if not language:
            labels = store.reference(reference)
            language = next(iter(labels.values()))["language"]

    if not cand_rounds:
        raise ValueError("Provide at least one --candidate-round to evaluate")
    base_rounds = list(baseline_rounds or [])
    cand_figs = round_figures(store, cand_rounds, reference)
    base_figs = round_figures(store, base_rounds, reference) if base_rounds else None
    rule_results = evaluate_rules(rules, cand_figs, base_figs)

    uses_held_out = any(r["part"] == "held_out" for r in rules)
    seen = feedback.held_out_seen(store, reference) if uses_held_out else None
    held_out_blocked = bool(seen and not allow_seen)
    passed = all(r["passed"] for r in rule_results) and not held_out_blocked
    ref_labels = store.reference(reference)
    ref_judged_by = next(iter(ref_labels.values()))["by"]
    ref_provenance = feedback.provenance_of(ref_judged_by)

    passed_n = sum(1 for r in rule_results if r["passed"])
    verdict_word = "PASSED" if passed else "FAILED"
    summary = (f"{cand_version} {verdict_word} ({passed_n} of {len(rule_results)} marks) against '{reference}'"
               + (f" (marks {marks['id']})" if marks else ""))
    if held_out_blocked:
        summary += f" — blocked: held-out part was already looked at ({seen['how']})"
    payload = {
        "structured": True,
        "passed": passed,
        "held_out_blocked": held_out_blocked,
        "held_out_seen": seen,
        "marks_journal": marks["id"] if marks else None,
        "language": language,
        "candidate": cand_version,
        "reference": reference,
        "reference_judged_by": ref_judged_by,
        "reference_provenance": ref_provenance,
        "candidate_rounds": cand_rounds,
        "baseline_rounds": base_rounds,
        "results": rule_results,
        "figures": {"candidate": cand_figs, "baseline": base_figs},
        "summary": summary,
    }
    if not dry_run:
        payload["journal"] = store.journal_add(
            "decision", summary, by=by, language=language, version=cand_version, details=payload)
    else:
        payload["journal"] = None
    return payload


def passing_decision(store: Store, language: str, candidate_version: str) -> dict | None:
    """Latest structured decision for this exact candidate version if it passed, else None."""
    row = store.db.execute(
        "SELECT id, at, by, summary, details_json FROM journal WHERE kind='decision' AND language=? AND version=? "
        "ORDER BY id DESC LIMIT 1", (language, candidate_version)).fetchone()
    if row is None:
        return None
    details = json.loads(row["details_json"] or "{}")
    if details.get("structured") and details.get("passed"):
        return {"journal": row["id"], "at": row["at"], "by": row["by"], "summary": row["summary"], **details}
    return None


def latest_decision(store: Store, language: str, candidate_version: str) -> dict | None:
    """Latest structured decision (pass or fail) for this candidate version, or None."""
    row = store.db.execute(
        "SELECT id, at, by, summary, details_json FROM journal WHERE kind='decision' AND language=? AND version=? "
        "ORDER BY id DESC LIMIT 1", (language, candidate_version)).fetchone()
    if row is None:
        return None
    details = json.loads(row["details_json"] or "{}")
    if not details.get("structured"):
        return None
    return {"journal": row["id"], "at": row["at"], "by": row["by"], "summary": row["summary"], **details}


# ---- 5.4: candidate authoring and versioning ----

def _pack_path(code: str) -> Path:
    path = prompt.PACKAGE / "languages" / f"{code}.json"
    if not code.isalpha() or not path.is_file():
        raise UnknownLanguage(f"No language pack '{code}'")
    return path


def _write_json_atomic(path: Path, data: dict) -> None:
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(partial, path)


def _write_text_atomic(path: Path, content: str) -> None:
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_text(content, encoding="utf-8")
    os.replace(partial, path)


def next_label(code: str) -> str:
    """Pick the next unused notes label for a language (e.g. hu10 -> hu11, de -> de1)."""
    data = json.loads(_pack_path(code).read_text(encoding="utf-8"))
    labels = [data.get("notes_label", "")]
    if data.get("candidate"):
        labels.append(data["candidate"].get("notes_label", ""))
    for h in data.get("history", []):
        labels.append(h.get("notes_label", ""))
    # Also scan files on disk so we never collide with a kept/abandoned label (e.g. hu9)
    for p in (prompt.PACKAGE / "languages").glob(f"{code}.language.*.txt"):
        labels.append(p.name.removeprefix(f"{code}.language.").removesuffix(".txt"))
    pat = re.compile(rf"^{re.escape(code)}(\d+)$")
    highest = 0
    for lbl in labels:
        m = pat.match(lbl or "")
        if m:
            highest = max(highest, int(m.group(1)))
    return f"{code}{highest + 1}"


def _active_rounds_for_version(store: Store, code: str, version: str) -> list:
    return store.db.execute(
        "SELECT o.round_id, o.status FROM rounds o JOIN batches b USING(batch_id) "
        "WHERE b.language=? AND o.prompt_version=? AND o.status IN ('pending','running','paused')",
        (code, version)).fetchall()


def _label_rel_path(source_rel: str, old_label: str, new_label: str) -> str:
    """Turn e.g. languages/hu.language.hu10.txt -> languages/hu.language.hu11.txt."""
    p = Path(source_rel)
    stem = p.stem  # e.g. hu.language.hu10 or hu-HU.hu10 or hu.language
    if old_label and stem.endswith(f".{old_label}"):
        base = stem[: -(len(old_label) + 1)]
    else:
        base = stem
    return str(p.with_name(f"{base}.{new_label}{p.suffix}"))


def _resolve_from_notes(code: str, data: dict, from_version: str | None) -> tuple[str, list[str], str]:
    """Return (core, note_files, notes_label) to branch a candidate from."""
    if not from_version or from_version == "live":
        return data.get("core", prompt.CORE), list(data.get("notes", [])), data.get("notes_label", "")
    for entry in reversed(data.get("history", [])):
        if from_version in (entry.get("version"), entry.get("notes_label")):
            return entry.get("core", prompt.CORE), list(entry.get("notes", [])), entry.get("notes_label", "")
    # Also allow branching from an existing on-disk notes label (like hu9 kept for later)
    lang_file = prompt.PACKAGE / "languages" / f"{code}.language.{from_version}.txt"
    if lang_file.is_file():
        files = [f"languages/{code}.language.{from_version}.txt"]
        main_country = (data.get("countries") or {}).get("main")
        if main_country:
            cult = prompt.PACKAGE / "cultures" / f"{code}-{main_country}.{from_version}.txt"
            if cult.is_file():
                files.append(f"cultures/{code}-{main_country}.{from_version}.txt")
        return data.get("core", prompt.CORE), files, from_version
    raise KeyError(f"Cannot find source version '{from_version}' in {code}")


def candidate_new(store: Store, code: str, *, from_version: str | None = None, label: str | None = None,
                  replace: bool = False, by: str = "owner") -> dict:
    """Create a new candidate version with its own note files; live notes are never touched."""
    path = _pack_path(code)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("candidate"):
        if not replace:
            raise ValueError(f"'{code}' already has a candidate ({data['candidate'].get('notes_label')}); "
                             "edit it, drop it, or pass --replace")
        old_cand = load_language(code, candidate=True)
        if _active_rounds_for_version(store, code, old_cand.prompt_version):
            raise ValueError(f"Candidate {old_cand.prompt_version} has open test rounds; wait or drop them first")

    core, src_files, src_label = _resolve_from_notes(code, data, from_version)
    new_lbl = label or next_label(code)
    if not LABEL_RE.fullmatch(new_lbl):
        raise ValueError("Candidate label must use letters, digits, '.', '_' and '-' only")
    if new_lbl == data.get("notes_label"):
        raise ValueError(f"Label '{new_lbl}' is already the live version's label")

    new_files: list[str] = []
    if src_files:
        for rel in src_files:
            src_path = prompt.PACKAGE / rel
            if not src_path.is_file():
                raise FileNotFoundError(f"Source note file missing: {rel}")
            target_rel = _label_rel_path(rel, src_label, new_lbl)
            target_path = prompt.PACKAGE / target_rel
            if target_path.exists():
                raise ValueError(f"Note file already exists: {target_rel}; choose another --label")
            target_path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(target_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(src_path.read_text(encoding="utf-8"))
            new_files.append(target_rel)
    else:
        target_rel = f"languages/{code}.language.{new_lbl}.txt"
        target_path = prompt.PACKAGE / target_rel
        if target_path.exists():
            raise ValueError(f"Note file already exists: {target_rel}; choose another --label")
        starter = (f"Language notes ({data['name']}). These explain meaning; they never decide a category by "
                   "themselves. Judge the author's stance and the whole post as above.\n")
        fd = os.open(target_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(starter)
        new_files.append(target_rel)

    data["candidate"] = {"core": core, "notes": new_files, "notes_label": new_lbl}
    _write_json_atomic(path, data)
    cand = load_language(code, candidate=True)
    details = {"label": new_lbl, "from": from_version or "live", "version": cand.prompt_version,
               "notes": new_files, "layers": layer_fingerprints(cand)}
    jid = store.journal_add(
        "candidate", f"{cand.name}: candidate {cand.prompt_version} ({new_lbl}) created from {from_version or 'live'}",
        by=by, language=code, version=cand.prompt_version, details=details)
    return {"journal": jid, **details}


def candidate_edit(store: Store, code: str, rel_path: str, content: str, *, by: str = "owner") -> dict:
    """Save edited text into one of the candidate's own note files. Live files and in-flight tests are protected."""
    path = _pack_path(code)
    data = json.loads(path.read_text(encoding="utf-8"))
    cand_cfg = data.get("candidate")
    if not cand_cfg:
        raise UnknownLanguage(f"'{code}' has no candidate version under training")
    cand_files = list(cand_cfg.get("notes", []))
    live_files = set(data.get("notes", []))
    if rel_path not in cand_files:
        raise ValueError(f"'{rel_path}' is not one of the candidate's note files ({cand_files})")
    if rel_path in live_files:
        raise ValueError(f"Refusing to edit '{rel_path}': it is used by the live version")

    before = load_language(code, candidate=True)
    active = _active_rounds_for_version(store, code, before.prompt_version)
    if active:
        raise ValueError(f"Cannot edit {before.prompt_version} while test round {active[0]['round_id']} is "
                         f"{active[0]['status']}")

    target = prompt.PACKAGE / rel_path
    old_text = target.read_text(encoding="utf-8")
    normalized = content.replace("\r\n", "\n")
    if normalized and not normalized.endswith("\n"):
        normalized += "\n"
    old_sha = hashlib.sha256(old_text.encode("utf-8")).hexdigest()[:16]
    new_sha = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
    _write_text_atomic(target, normalized)
    after = load_language(code, candidate=True)
    details = {
        "file": rel_path, "old_sha256": old_sha, "new_sha256": new_sha,
        "old_version": before.prompt_version, "new_version": after.prompt_version,
        "lines": len(normalized.splitlines()), "words": len(normalized.split()),
    }
    jid = store.journal_add(
        "candidate_edit",
        f"{after.name}: edited {rel_path} ({before.prompt_version} -> {after.prompt_version})",
        by=by, language=code, version=after.prompt_version, details=details)
    return {"journal": jid, **details}


def candidate_drop(store: Store, code: str, *, reason: str, by: str = "owner") -> dict:
    """Remove the active candidate from the language pack (its files stay on disk). Logged."""
    path = _pack_path(code)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("candidate"):
        raise UnknownLanguage(f"'{code}' has no candidate version under training")
    cand = load_language(code, candidate=True)
    active = _active_rounds_for_version(store, code, cand.prompt_version)
    if any(r["status"] == "running" for r in active):
        raise ValueError(f"Candidate {cand.prompt_version} has a running test round; wait for it to finish")
    retired = []
    for r in active:
        store.set_round_status(r["round_id"], "blocked")
        store.event("replaced", r["round_id"], f"candidate dropped: {reason}")
        retired.append(r["round_id"])
    data.pop("candidate")
    _write_json_atomic(path, data)
    details = {"dropped": cand.prompt_version, "label": cand.notes_label, "reason": reason, "retired": retired}
    jid = store.journal_add(
        "candidate_drop", f"{cand.name}: candidate {cand.prompt_version} dropped: {reason}",
        by=by, language=code, version=cand.prompt_version, details=details)
    return {"journal": jid, **details}


def _file_info(rel: str, compare_text: str | None = None) -> dict:
    p = prompt.PACKAGE / rel
    text = p.read_text(encoding="utf-8") if p.is_file() else ""
    info = {"path": rel, "content": text, "lines": len(text.splitlines()), "words": len(text.split())}
    if compare_text is not None:
        diff = list(difflib.unified_diff(
            compare_text.splitlines(), text.splitlines(), fromfile="live", tofile=rel, lineterm=""))
        info["diff"] = diff
    return info


# ---- 5.5: one-click candidate test plans + auto-score + auto-decide ----

def _plans_path(settings: Settings) -> Path:
    return settings.data_dir / PLANS_FILE


def load_test_plans(settings: Settings) -> list[dict]:
    path = _plans_path(settings)
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _save_test_plans(settings: Settings, plans: list[dict]) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    _write_json_atomic(_plans_path(settings), plans)


def _reference_rows_in_store(store: Store, settings: Settings, language: str, reference: str,
                             item_ids: list[str]) -> list[dict]:
    """Find the stored post rows (header, item_id, text, cells) for reference item_ids."""
    job_id = feedback._reference_job(store, reference)
    batch_ids: list[str] = []
    if job_id:
        try:
            batch_ids = feedback._job_batches(feedback._job(store, settings, job_id))
        except KeyError:
            batch_ids = []
    all_lang_batches = [r["batch_id"] for r in store.db.execute(
        "SELECT batch_id FROM batches WHERE language=? ORDER BY created_at", (language,))]
    search_batches = batch_ids + [b for b in all_lang_batches if b not in set(batch_ids)]
    wanted = set(item_ids)
    found: dict[str, dict] = {}
    for bid in search_batches:
        if len(found) == len(wanted):
            break
        for r in store.db.execute("SELECT item_id, text, their_raw FROM rows WHERE batch_id=?", (bid,)):
            item = str(r["item_id"]).strip()
            if item in wanted and item not in found:
                found[item] = {"item_id": item, "text": r["text"], "their_raw": r["their_raw"]}
    return [found[i] for i in item_ids if i in found]


def _write_test_sheet(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    wb = Workbook()
    ws = wb.active
    ws.title = "Posts"
    has_flag = any(r["their_raw"] for r in rows)
    ws.append(["ID", "Content", "Category"] if has_flag else ["ID", "Content"])
    for r in rows:
        ws.append([r["item_id"], r["text"], r["their_raw"]] if has_flag else [r["item_id"], r["text"]])
    wb.save(path)
    os.chmod(path, 0o600)


def _existing_live_practice_rounds(store: Store, language: str, live_version: str,
                                   practice_ids: set[str]) -> list[str]:
    """Completed rounds of the live version that already answered practice items."""
    if not practice_ids:
        return []
    rounds = []
    for r in store.db.execute(
            "SELECT DISTINCT o.round_id FROM rounds o JOIN batches b USING(batch_id) "
            "JOIN results res ON res.round_id=o.round_id JOIN rows w ON w.batch_id=res.batch_id AND w.row_no=res.row_no "
            "WHERE b.language=? AND o.prompt_version=? AND o.status='complete' ORDER BY o.created_at",
            (language, live_version)):
        rid = r["round_id"]
        hit = store.db.execute(
            "SELECT 1 FROM results res JOIN rows w ON w.batch_id=res.batch_id AND w.row_no=res.row_no "
            "WHERE res.round_id=? LIMIT 1", (rid,)).fetchone()
        if hit:
            rounds.append(rid)
    # Filter to rounds that actually intersect practice_ids
    matched = []
    for rid in rounds:
        ids = {str(x[0]).strip() for x in store.db.execute(
            "SELECT w.item_id FROM results res JOIN rows w ON w.batch_id=res.batch_id AND w.row_no=res.row_no "
            "WHERE res.round_id=?", (rid,))}
        if ids & practice_ids:
            matched.append(rid)
    return matched


def start_test(store: Store, engine, settings: Settings, code: str, reference: str, *,
               part: str = "all", max_practice: int = 0, rules: list[dict] | None = None,
               with_baseline: bool = True, by: str = "owner") -> dict:
    """One-click candidate test: build test sheet from reference, log pass marks first, queue candidate + live baseline."""
    from .service import add_file

    if part not in PARTS:
        raise ValueError(f"part must be one of {PARTS}")
    live = load_language(code)
    cand = load_language(code, candidate=True)
    if cand.prompt_version == live.prompt_version:
        raise ValueError("Candidate instructions are identical to the live version; edit the candidate first")

    labels = store.reference(reference)
    ref_lang = next(iter(labels.values()))["language"]
    if ref_lang != code:
        raise ValueError(f"Reference set '{reference}' is for '{ref_lang}', not '{code}'")

    held_out_ids = sorted(i for i, x in labels.items() if x["part"] == "held_out")
    practice_ids = sorted(i for i, x in labels.items() if x["part"] == "practice")
    ref_judged_by = next(iter(labels.values()))["by"]
    ref_provenance = feedback.provenance_of(ref_judged_by)
    has_people_refs = any(
        feedback.provenance_of(row["by"]) == "people"
        for row in store.db.execute(
            "SELECT DISTINCT by FROM reference_labels WHERE language=?", (code,)
        ).fetchall()
    )
    if ref_provenance == "assistant" and has_people_refs and part in ("all", "held_out"):
        if part == "held_out":
            raise ValueError(
                f"Reference set '{reference}' was judged by an assistant ({ref_judged_by}); "
                f"because '{code}' already has people-judged reference sets, assistant sets are practice-only."
            )
        held_out_ids = []
    if part in ("all", "held_out") and held_out_ids:
        seen = feedback.held_out_seen(store, reference)
        if seen:
            raise ValueError(f"The held-out part of '{reference}' was already looked at ({seen['how']}); "
                             "use --part practice or a reference set with an unseen held-out part")

    if part == "held_out":
        chosen_practice, chosen_held = [], held_out_ids
    elif part == "practice":
        chosen_practice, chosen_held = practice_ids, []
    else:
        chosen_practice, chosen_held = practice_ids, held_out_ids

    if max_practice > 0 and len(chosen_practice) > max_practice:
        chosen_practice = sorted(
            chosen_practice,
            key=lambda i: hashlib.sha256(f"{reference}:{cand.prompt_version}:{i}".encode()).hexdigest()
        )[:max_practice]

    chosen_ids = chosen_practice + chosen_held
    if not chosen_ids:
        raise ValueError(f"Reference set '{reference}' has no posts in part '{part}'")

    stored_rows = _reference_rows_in_store(store, settings, code, reference, chosen_ids)
    if not stored_rows:
        raise ValueError(f"None of the posts in '{reference}' are stored in {code} batches yet")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    test_dir = settings.data_dir / "training_tests"
    sheet_path = test_dir / f"test_{code}_{cand.notes_label}_{reference}_{stamp}.xlsx"
    _write_test_sheet(sheet_path, stored_rows)
    batch_id, _ = add_file(store, settings, sheet_path, code)

    # Row numbers in the new test sheet (row 1 is header, data starts at row 2)
    held_set = set(chosen_held)
    prac_set = set(chosen_practice)
    held_row_nos = [idx + 2 for idx, r in enumerate(stored_rows) if r["item_id"] in held_set]
    prac_sure = sum(1 for r in stored_rows if r["item_id"] in prac_set and not labels[r["item_id"]]["unsure"])
    held_sure = sum(1 for r in stored_rows if r["item_id"] in held_set and not labels[r["item_id"]]["unsure"])

    # Queue candidate round first (priority=1 test round)
    cand_round = engine.plan_round(batch_id, "all", fresh=False, candidate=True, test=True)
    store.journal_add(
        "queue", f"test candidate {cand.prompt_version} against '{reference}': test round {cand_round} planned "
                 f"({len(stored_rows)} rows)",
        by=by, language=code, version=cand.prompt_version,
        details={"round": cand_round, "test": True, "candidate": True, "reference": reference})

    baseline_rounds: list[str] = []
    live_test_round = None
    if with_baseline:
        if held_row_nos:
            # Queue live version fresh on held-out rows in the same session
            live_test_round = engine.plan_round(batch_id, "rows", held_row_nos, fresh=True, candidate=False, test=True)
            baseline_rounds.append(live_test_round)
            store.journal_add(
                "queue", f"fresh live baseline {live.prompt_version} on held-out rows of '{reference}': "
                         f"test round {live_test_round} planned ({len(held_row_nos)} rows)",
                by=by, language=code, version=live.prompt_version,
                details={"round": live_test_round, "test": True, "candidate": False, "reference": reference})
        elif prac_set:
            live_test_round = engine.plan_round(batch_id, "all", fresh=True, candidate=False, test=True)
            baseline_rounds.append(live_test_round)
            store.journal_add(
                "queue", f"fresh live baseline {live.prompt_version} on practice rows of '{reference}': "
                         f"test round {live_test_round} planned ({len(stored_rows)} rows)",
                by=by, language=code, version=live.prompt_version,
                details={"round": live_test_round, "test": True, "candidate": False, "reference": reference})
        if held_row_nos and prac_set:
            # Also gather existing completed live rounds covering practice items so practice marks have a baseline
            for rid in _existing_live_practice_rounds(store, code, live.prompt_version, prac_set):
                if rid not in baseline_rounds:
                    baseline_rounds.append(rid)

    has_held_base = bool(held_row_nos and live_test_round)
    has_prac_base = bool(prac_set and (
        (not held_row_nos and live_test_round) or
        any(rid != live_test_round for rid in baseline_rounds)
    ))
    chosen_rules = validate_rules(rules) if rules is not None else default_rules(
        get_noise(store, code),
        has_held_out=bool(held_row_nos),
        has_practice=bool(prac_set),
        has_held_out_baseline=has_held_base,
        has_practice_baseline=has_prac_base,
        held_out_sure=held_sure,
        practice_sure=prac_sure,
    )
    marks = log_marks(store, language=code, candidate_version=cand.prompt_version, reference=reference,
                      rules=chosen_rules, by=by, baseline_rounds=baseline_rounds,
                      note=f"auto-logged by test ({part}, {len(stored_rows)} rows)")

    plan = {
        "plan_id": f"plan-{code}-{cand.notes_label}-{stamp}",
        "language": code,
        "candidate_version": cand.prompt_version,
        "live_version": live.prompt_version,
        "reference": reference,
        "part": part,
        "batch_id": batch_id,
        "rows": len(stored_rows),
        "held_out_rows": len(held_row_nos),
        "practice_rows": len(stored_rows) - len(held_row_nos),
        "candidate_round": cand_round,
        "live_test_round": live_test_round,
        "baseline_rounds": baseline_rounds,
        "marks_journal": marks["journal"],
        "status": "running",
        "decision_journal": None,
        "created_at": int(time.time()),
        "by": by,
    }
    plans = load_test_plans(settings)
    plans.append(plan)
    _save_test_plans(settings, plans)
    return plan


def _watched_rounds(plan: dict) -> list[str]:
    rounds = [plan["candidate_round"]]
    if plan.get("live_test_round"):
        rounds.append(plan["live_test_round"])
    return rounds


def _already_scored(store: Store, round_id: str, reference: str) -> bool:
    for row in store.db.execute("SELECT details_json FROM journal WHERE kind='score' ORDER BY id DESC"):
        details = json.loads(row["details_json"] or "{}")
        if details.get("round") == round_id and details.get("reference") == reference:
            return True
    return False


def settle_test_plans(store: Store, settings: Settings, *, only_round: str | None = None) -> list[dict]:
    """Check running test plans: when all rounds finish, auto-score and run `decide` (by='system')."""
    from . import training

    plans = load_test_plans(settings)
    if not plans:
        return []
    changed = False
    decisions: list[dict] = []
    for plan in plans:
        if plan.get("status") != "running":
            continue
        watched = _watched_rounds(plan)
        if only_round and only_round not in watched:
            continue
        statuses = {}
        for rid in watched:
            try:
                statuses[rid] = store.round(rid)["status"]
            except KeyError:
                statuses[rid] = "missing"
        if any(s in ("pending", "running", "paused") for s in statuses.values()):
            continue
        if any(s != "complete" for s in statuses.values()):
            bad = ", ".join(f"{r} ({s})" for r, s in statuses.items() if s != "complete")
            summary = (f"{plan['candidate_version']} FAILED: test did not finish ({bad})")
            payload = {
                "structured": True, "passed": False, "held_out_blocked": False, "held_out_seen": None,
                "marks_journal": plan["marks_journal"], "language": plan["language"],
                "candidate": plan["candidate_version"], "reference": plan["reference"],
                "candidate_rounds": [plan["candidate_round"]], "baseline_rounds": plan["baseline_rounds"],
                "results": [], "incomplete": statuses, "summary": summary,
            }
            jid = store.journal_add("decision", summary, by="system", language=plan["language"],
                                    version=plan["candidate_version"], details=payload)
            plan["status"] = "incomplete"
            plan["decision_journal"] = jid
            changed = True
            decisions.append({**payload, "journal": jid})
            continue
        # All watched rounds completed: score each once, then run decide
        for rid in watched:
            if not _already_scored(store, rid, plan["reference"]):
                training.score(store, rid, plan["reference"], by="system")
        result = decide(store, marks_journal=plan["marks_journal"],
                        candidate_rounds=[plan["candidate_round"]],
                        baseline_rounds=plan["baseline_rounds"],
                        reference=plan["reference"], by="system")
        # Record a practice lesson automatically if practice rows were part of the test
        if plan.get("practice_rows", 0) > 0:
            try:
                from . import lessons as lessons_mod
                lessons_mod.record_lesson(store, settings, plan["language"], plan["reference"],
                                          plan["live_version"], plan["candidate_version"],
                                          part="practice", by="system")
            except Exception:  # noqa: BLE001 - a missing baseline never blocks the decision
                pass
        plan["status"] = "decided"
        plan["decision_journal"] = result["journal"]
        changed = True
        decisions.append(result)
    if changed:
        _save_test_plans(settings, plans)
    return decisions


def on_test_round_done(store: Store, settings: Settings, round_id: str) -> list[dict]:
    """Hook called by Service when a test round finishes."""
    return settle_test_plans(store, settings, only_round=round_id)


# ---- full state for CLI `candidate show --json` and SwiftUI Training page ----

def candidate_state(store: Store, settings: Settings, code: str) -> dict:
    """Everything the Training page needs for one language's loop: live, candidate + diff, marks, test plan, decision, history."""
    path = _pack_path(code)
    data = json.loads(path.read_text(encoding="utf-8"))
    live = load_language(code)
    live_files = [_file_info(rel) for rel in live.note_files]

    cand_info = None
    can_edit = False
    can_promote = False
    promote_blocked_reason = None
    cand_version = None
    if data.get("candidate"):
        cand = load_language(code, candidate=True)
        cand_version = cand.prompt_version
        cand_files = []
        for idx, rel in enumerate(cand.note_files):
            compare = live_files[idx]["content"] if idx < len(live_files) else ""
            cand_files.append(_file_info(rel, compare_text=compare))
        active = _active_rounds_for_version(store, code, cand.prompt_version)
        can_edit = not active
        passed_dec = passing_decision(store, code, cand.prompt_version)
        if passed_dec and cand.prompt_version != live.prompt_version:
            prov = passed_dec.get("reference_provenance")
            if not prov and passed_dec.get("reference"):
                try:
                    prov = feedback.provenance_of(next(iter(store.reference(passed_dec["reference"]).values()))["by"])
                except KeyError:
                    prov = "assistant"
            if prov == "people":
                can_promote = True
            else:
                promote_blocked_reason = (
                    f"Passing decision rested on an assistant-judged reference set ('{passed_dec.get('reference')}'); "
                    "a people-judged held-out set or owner override is required to promote."
                )
        cand_info = {
            "version": cand.prompt_version,
            "core": cand.core,
            "notes_label": cand.notes_label,
            "same_as_live": cand.prompt_version == live.prompt_version,
            "files": cand_files,
            "active_rounds": [{"round_id": r["round_id"], "status": r["status"]} for r in active],
        }

    # Latest structured pass_marks & decision for this candidate (or latest for language if no candidate)
    marks_entry = _find_marks_entry(store, None, cand_version, None) if cand_version else None
    decision_entry = latest_decision(store, code, cand_version) if cand_version else None

    # Latest test plan for this candidate (with live round progress)
    plans = [p for p in load_test_plans(settings)
             if p.get("language") == code and (not cand_version or p.get("candidate_version") == cand_version)]
    test_plan = None
    if plans:
        plan = dict(plans[-1])
        round_progress = []
        for rid in _watched_rounds(plan):
            try:
                rrow = store.round(rid)
                counts = store.task_counts(rid)
                round_progress.append({
                    "round_id": rid, "version": rrow["prompt_version"], "status": rrow["status"],
                    "done": counts["done"], "failed": counts["failed"], "pending": counts["pending"],
                    "total": sum(counts.values()),
                })
            except KeyError:
                pass
        plan["round_progress"] = round_progress
        test_plan = plan

    history = []
    for entry in reversed(data.get("history", [])):
        files_ok = all((prompt.PACKAGE / rel).is_file() for rel in entry.get("notes", []))
        history.append({**entry, "can_rollback": files_ok})

    basis = ("tested" if (live.tested_with or {}).get("prompt_version") == live.prompt_version else
             "released by the owner" if any(r.get("prompt_version") == live.prompt_version
                                            for r in live.released or []) else None)

    return {
        "language": code,
        "name": live.name,
        "tested": live.tested,
        "released": basis is not None,
        "release_basis": basis,
        "live": {
            "version": live.prompt_version,
            "core": live.core,
            "notes_label": live.notes_label,
            "files": live_files,
        },
        "candidate": cand_info,
        "can_edit": can_edit,
        "can_promote": can_promote,
        "promote_blocked_reason": promote_blocked_reason,
        "noise": get_noise(store, code),
        "marks": marks_entry,
        "test_plan": test_plan,
        "decision": decision_entry,
        "history": history,
    }
