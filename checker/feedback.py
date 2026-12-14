"""Expert answers in, errors out (UI review 2026-12-11, steps 5.1 and 5.2).

`feedback import`: reads a returned experts' sheet (the "1 Your categories" tab of the sheet {spot} sends: ID,
YOUR CATEGORY, IHRA example, note; or any sheet with an ID column and a category column), checks every ID
against the job, and stores the answers as a reference set that is never changed. A copy of the file is kept
with its fingerprint. The set is split, the same way every time, into a practice part (its errors may be read
and trained on) and a held-out part (it decides one candidate). Logged.

`errors`: where one version of the instructions and a reference set differ: false alarms, misses and wrong
categories, with {spot}'s reason and quote next to the reference answer and note.

The held-out rule, kept by code: a held-out part decides one candidate only. Opening its errors logs it as
looked at; from then on it is practice, and `score` reports it as `held_out_seen`, never as `held_out`. A
held-out part that a later reference set mostly (at least half of it) uses as practice counts as looked at
too, and posts an earlier set already used as practice are never put in a new held-out part.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from openpyxl import load_workbook

from . import jobs
from .config import Settings
from .prompt import load_language
from .store import Store
from .taxonomy import CLEAN, _key, read_flag

PARTS = ("practice", "held_out")
JUDGED_BY = "client-experts"
ASSISTANT_JUDGES = {"claude", "antigravity", "assistant", "ai", "gpt", "gemini", "codex"}


def provenance_of(judged_by: str | None) -> str:
    """Return 'assistant' for AI-assistant reference sets, or 'people' for human-judged sets."""
    low = (judged_by or "").strip().lower()
    if not low or low in ASSISTANT_JUDGES or any(t in low for t in ("claude", "assistant", "antigravity", "gpt", "gemini")):
        return "assistant"
    return "people"
HELD_OUT_SHARE = 0.2
# the answer options of the sheet's own drop-down that mean "no answer from me"
UNDECIDED = {_key(x) for x in ("Cannot decide", "Can't decide", "Cannot judge", "Not sure", "Unsure", "Undecided",
                               "Nem tudom eldönteni", "Nem eldönthető")}
ID_HEADERS = {"id", "item id", "item number", "post id", "azonosito", "azonosító", "sorszam", "sorszám"}
NOT_THEIRS = ("spot", "assigned", "their", "suggest", "sender")
MAX_LISTED = 10


class FeedbackError(ValueError):
    """The sheet cannot be stored as it is; the message says what to fix."""


def _id(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    text = str(value).strip()
    return text[: text.index(".")] if re.fullmatch(r"\d+\.0+", text) else text


def _text(value: object) -> str:
    return "" if value is None else " ".join(str(value).split())


def _listed(ids: list[str]) -> str:
    more = f" and {len(ids) - MAX_LISTED} more" if len(ids) > MAX_LISTED else ""
    return ", ".join(ids[:MAX_LISTED]) + more


def _columns(header: list[str]) -> dict | None:
    low = [h.lower() for h in header]
    found = {"id": next((i for i, h in enumerate(low) if h in ID_HEADERS), None)}
    if found["id"] is None:
        return None
    found["category"] = next((i for i, h in enumerate(low) if h == "your category"), None)
    if found["category"] is None:
        found["category"] = next((i for i, h in enumerate(low) if ("categor" in h or "kategór" in h or "kategor" in h)
                                  and not any(w in h for w in NOT_THEIRS)), None)
    found["ihra"] = next((i for i, h in enumerate(low) if "ihra" in h), None)
    found["note"] = next((i for i, h in enumerate(low) if ("note" in h or "megjegyz" in h) and "spot" not in h
                          and i != found["category"]), None)
    found["view"] = next((i for i, h in enumerate(low) if "your view" in h), None)
    return found


def _tables(path: Path):
    """Every worksheet with its header row (one of the first five rows holding an ID column) and data rows."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet in book.worksheets:
            sheet.reset_dimensions()
            rows = list(sheet.iter_rows(values_only=True))
            for at, values in enumerate(rows[:5]):
                header = [_text(v) for v in (values or ())]
                columns = _columns(header)
                if columns:
                    yield sheet.title, header, columns, rows[at + 1:]
                    break
    finally:
        book.close()


def read_answers(path: Path) -> dict:
    """The experts' answers as written, by ID; nothing is judged or changed here."""
    if path.suffix.lower() != ".xlsx":
        raise FeedbackError("The experts' answers must be an .xlsx file")
    tables = list(_tables(path))
    with_category = [t for t in tables if t[2]["category"] is not None]
    if not with_category:
        raise FeedbackError("No worksheet has an ID column and a category column (for example 'YOUR CATEGORY')")
    chosen = next((t for t in with_category if "your category" in [h.lower() for h in t[1]]), with_category[0])
    title, header, columns, rows = chosen
    answers, seen, duplicates = [], set(), []
    for values in rows:
        values = list(values or ())
        get = lambda name: values[columns[name]] if columns[name] is not None and columns[name] < len(values) else None
        item = _id(get("id"))
        if not item:
            continue
        if item in seen:
            duplicates.append(item)
        seen.add(item)
        answers.append({"item_id": item, "category": _text(get("category")), "ihra": _text(get("ihra")),
                        "note": _text(get("note"))})
    if duplicates:
        raise FeedbackError(f"These IDs appear more than once in '{title}': {_listed(duplicates)}")
    views = {}
    for other_title, _, other, other_rows in tables:
        if other_title == title or other["view"] is None:
            continue
        for values in other_rows:
            values = list(values or ())
            item = _id(values[other["id"]] if other["id"] < len(values) else None)
            view = _text(values[other["view"]] if other["view"] < len(values) else None)
            if item and view:
                views[item] = view
    for answer in answers:
        answer["view"] = views.get(answer["item_id"], "")
    return {"worksheet": title, "columns": {k: (header[v] if v is not None else None) for k, v in columns.items()},
            "answers": answers}


def _job(store: Store, settings: Settings, job_id: str) -> dict:
    job = next((j for j in jobs.grouped(store, settings) if j["id"] == job_id), None)
    if job is None:
        raise KeyError(f"No job '{job_id}'")
    return job


def _job_batches(job: dict) -> list[str]:
    return [p["batch"]["batch_id"] for p in job["parts"] if p["batch"] is not None]


def _split(name: str, labels: list[dict], share: float, trained: set[str] = frozenset()) -> None:
    """Per category (and 'cannot decide'), the same share is held out; which posts is fixed by name and ID.
    Posts an earlier version was already written from (trained) are practice: they cannot test it fairly."""
    groups = defaultdict(list)
    for label in labels:
        if label["item_id"] in trained:
            label["part"] = "practice"
            continue
        groups["unsure" if label["unsure"] else label["category"]].append(label)
    for group in groups.values():
        group.sort(key=lambda x: hashlib.sha256(f"{name}:{x['item_id']}".encode()).hexdigest())
        held = round(len(group) * share)
        for i, label in enumerate(group):
            label["part"] = "held_out" if i < held else "practice"


def import_answers(store: Store, settings: Settings, path: Path, job_id: str, *, by: str, name: str | None = None,
                   judged_by: str = JUDGED_BY, held_out_share: float = HELD_OUT_SHARE, check: bool = False) -> dict:
    """Check a returned experts' sheet against the job and, unless check, store it as a reference set. Logged."""
    if not 0 <= held_out_share <= 1:
        raise FeedbackError("The held-out share must be between 0 and 1")
    job = _job(store, settings, job_id)
    language = job["language"]
    load_language(language)
    name = name or f"experts-{language}-{time.strftime('%Y%m%d')}"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise FeedbackError("A reference set name has letters, digits, '.', '_' and '-' only")
    if store.db.execute("SELECT 1 FROM reference_labels WHERE name=?", (name,)).fetchone():
        raise FeedbackError(f"Reference set '{name}' exists and is never changed; choose another --name")
    sheet = read_answers(path)
    batches = _job_batches(job)
    known = {}
    for batch_id in batches:
        for r in store.db.execute("SELECT item_id FROM rows WHERE batch_id=?", (batch_id,)):
            known.setdefault(_id(r["item_id"]), str(r["item_id"]))
    unknown = [a["item_id"] for a in sheet["answers"] if a["item_id"] not in known]
    if unknown:
        raise FeedbackError(f"{len(unknown)} IDs are not rows of {job['name']} that {{spot}} has received: "
                            f"{_listed(unknown)}")
    labels, unreadable, blank, blank_with_note = [], [], 0, 0
    for answer in sheet["answers"]:
        if not answer["category"]:
            blank += 1
            blank_with_note += bool(answer["note"] or answer["ihra"] or answer["view"])
            continue
        undecided = _key(answer["category"]) in UNDECIDED
        flag = read_flag(answer["category"])
        if not undecided and (flag.status != "ok" or flag.category is None):
            unreadable.append(f"{answer['item_id']} ('{answer['category'][:40]}')")
            continue
        note = " · ".join(x for x in (f"IHRA {answer['ihra']}" if answer["ihra"] else "", answer["note"],
                                      f"on SPOT's answer: {answer['view']}" if answer["view"] else "") if x)
        labels.append({"item_id": known[answer["item_id"]], "category": "Cannot decide" if undecided else flag.category,
                       "unsure": undecided, "also": [], "note": note})
    if unreadable:
        raise FeedbackError(f"{len(unreadable)} categories are not one of the categories: {_listed(unreadable)}")
    if not labels:
        raise FeedbackError(f"No category is filled in ({blank} rows left blank)")
    trained = {r["item_id"] for r in store.db.execute(
        "SELECT DISTINCT item_id FROM reference_labels WHERE language=? AND part='practice'", (language,))}
    _split(name, labels, held_out_share, trained)
    parts = Counter(x["part"] for x in labels)
    summary = {
        "name": name, "job": job_id, "job_name": job["name"], "language": language, "judged_by": judged_by,
        "file": str(path), "worksheet": sheet["worksheet"], "columns": sheet["columns"], "rows_in_sheet":
        len(sheet["answers"]), "posts": len(labels), "left_blank": blank, "blank_with_note": blank_with_note,
        "cannot_decide": sum(x["unsure"] for x in labels),
        "categories": dict(Counter(x["category"] for x in labels if not x["unsure"]).most_common()),
        "parts": {p: parts.get(p, 0) for p in PARTS}, "held_out_share": held_out_share,
        "already_practice": sum(x["item_id"] in trained for x in labels),
        "split_rule": "posts earlier sets used as practice stay practice; of the rest, per category, the posts "
                      "with the lowest sha256('NAME:ID') are held out", "stored": False}
    if check:
        return summary
    data = path.read_bytes()
    summary["sha256"] = hashlib.sha256(data).hexdigest()
    folder = settings.data_dir / "feedback"
    folder.mkdir(mode=0o700, exist_ok=True)
    copy = folder / f"{name}{path.suffix.lower()}"
    fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # never overwrite
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)
    try:
        store.reference_add(name, language, labels, judged_by)
    except Exception:
        copy.unlink()
        raise
    summary.update(copy=str(copy), stored=True)
    summary["journal"] = store.journal_add(
        "reference", f"reference set '{name}' stored from {path.name}: {len(labels)} posts judged by {judged_by} "
        f"(practice {parts.get('practice', 0)}, held out {parts.get('held_out', 0)}; {blank} left blank, "
        f"{summary['cannot_decide']} cannot decide), checked against {job['name']}",
        by=by, language=language, details={k: v for k, v in summary.items() if k != "stored"})
    return summary


# ---- the held-out rule ----

def held_out_seen(store: Store, name: str) -> dict | None:
    """How the held-out part of a reference set was looked at, or None while it may still decide a candidate."""
    for entry in store.db.execute("SELECT id, at, by, version, details_json FROM journal WHERE kind='looked_at' "
                                  "ORDER BY id"):
        details = json.loads(entry["details_json"] or "{}")
        if details.get("reference") == name and details.get("part") == "held_out":
            return {"how": "its errors were opened", "journal": entry["id"], "at": entry["at"], "by": entry["by"],
                    "version": entry["version"]}
    own = store.db.execute("SELECT language, MIN(created_at) AS at FROM reference_labels WHERE name=? "
                           "AND part='held_out'", (name,)).fetchone()
    if own is None or own["at"] is None:
        return None
    later = store.db.execute(
        "SELECT name, MIN(created_at) AS at, COUNT(*) AS shared FROM reference_labels WHERE language=? AND name<>? "
        "AND part='practice' AND created_at>=? AND item_id IN (SELECT item_id FROM reference_labels WHERE name=? "
        "AND part='held_out') GROUP BY name HAVING 2*COUNT(*) >= (SELECT COUNT(*) FROM reference_labels WHERE "
        "name=? AND part='held_out') ORDER BY at LIMIT 1", (own["language"], name, own["at"], name, name)).fetchone()
    if later:
        return {"how": f"it is practice in the later set '{later['name']}'", "journal": None, "at": later["at"],
                "by": None, "version": None}
    return None


# ---- errors ----

def _versions(store: Store, language: str) -> list[str]:
    return [r["prompt_version"] for r in store.db.execute(
        "SELECT o.prompt_version, MAX(o.created_at) AS at FROM rounds o JOIN batches b USING(batch_id) "
        "WHERE b.language=? GROUP BY o.prompt_version ORDER BY at DESC", (language,))]


def resolve_version(store: Store, language: str, version: str | None) -> str:
    live = load_language(language).prompt_version
    if not version or version == "live":
        return live
    known = _versions(store, language)
    if version in known:
        return version
    hits = [v for v in known if v.startswith(version) or re.sub(r"-[0-9a-f]{12}$", "", v) == version]
    if len(hits) != 1:
        raise KeyError(f"Version '{version}' {'is not unique' if hits else 'has no answers'} in {language}; "
                       f"known: {', '.join(known)}")
    return hits[0]


def _reference_job(store: Store, name: str) -> str | None:
    for entry in store.db.execute("SELECT details_json FROM journal WHERE kind='reference' ORDER BY id DESC"):
        details = json.loads(entry["details_json"] or "{}")
        if details.get("name") == name:
            return details.get("job")
    return None


def errors(store: Store, settings: Settings, reference: str, version: str | None = None, part: str = "practice",
           *, by: str, with_text: bool = False) -> dict:
    """Where a version and a reference set differ. Opening a held-out part logs it as looked at, once."""
    if part not in (*PARTS, "all"):
        raise ValueError("part must be practice, held_out or all")
    labels = store.reference(reference)
    language = next(iter(labels.values()))["language"]
    version = resolve_version(store, language, version)
    job_id = _reference_job(store, reference)
    if job_id:
        batches = _job_batches(_job(store, settings, job_id))
    else:
        batches = [r["batch_id"] for r in store.db.execute("SELECT batch_id FROM batches WHERE language=?",
                                                           (language,))]
    wanted = [i for i, x in labels.items() if part in ("all", x["part"])]
    held = sum(labels[i]["part"] == "held_out" for i in wanted)
    seen = held_out_seen(store, reference)
    if held and seen is None:
        store.journal_add("looked_at", f"held-out part of '{reference}' opened ({held} posts) against {version}: "
                          "it is practice from now and cannot decide a candidate again", by=by, language=language,
                          version=version, details={"reference": reference, "part": "held_out", "posts": held})
        seen = held_out_seen(store, reference)
    answers = {}
    marks = ",".join("?" * len(batches)) or "''"
    for r in store.db.execute(
            "SELECT w.item_id, w.batch_id, w.row_no, w.text, r.category, r.reason, r.quote, r.unsure, r.verdict, "
            f"r.created_at, o.round_no FROM results r JOIN rounds o USING(round_id) JOIN rows w ON "
            f"w.batch_id=r.batch_id AND w.row_no=r.row_no WHERE o.prompt_version=? AND r.batch_id IN ({marks})",
            (version, *batches)):
        item = str(r["item_id"]).strip()
        if item in labels and (item not in answers or (r["created_at"], r["round_no"]) >
                               (answers[item]["created_at"], answers[item]["round_no"])):
            answers[item] = r
    counts = Counter()
    found = []
    for item in wanted:
        label, answer = labels[item], answers.get(item)
        counts["judged"] += 1
        if answer is None or not answer["category"]:
            counts["not_answered"] += 1
            continue
        if label["unsure"]:
            counts["reference_unsure"] += 1
            continue
        counts["sure"] += 1
        theirs, ours = label["category"], answer["category"]
        if theirs == CLEAN and ours != CLEAN:
            kind = "false_alarm"
        elif theirs != CLEAN and ours == CLEAN:
            kind = "miss"
        else:
            # agreeing means the same answer to "antisemitic or not", as in `score`; the category is counted apart
            counts["agree"] += 1
            if theirs == CLEAN or ours == theirs or ours in json.loads(label["also_json"]):
                counts["same_category" if theirs != CLEAN else "agree_clean"] += 1
                continue
            kind = "wrong_category"
        counts[kind] += 1
        entry = {"item_id": item, "kind": kind, "part": label["part"], "batch_id": answer["batch_id"],
                 "row_no": answer["row_no"],
                 "spot": {"category": ours, "reason": answer["reason"] or "", "quote": answer["quote"] or "",
                          "unsure": bool(answer["unsure"]), "round": answer["round_no"]},
                 "reference": {"category": theirs, "also": json.loads(label["also_json"]), "note": label["note"]}}
        if with_text:
            entry["text"] = answer["text"]
        found.append(entry)
    order = {"false_alarm": 0, "miss": 1, "wrong_category": 2}
    found.sort(key=lambda e: (order[e["kind"]], e["batch_id"], e["row_no"]))
    for key in ("judged", "sure", "agree", "same_category", "agree_clean", "false_alarm", "miss",
                "wrong_category", "reference_unsure", "not_answered"):
        counts.setdefault(key, 0)
    return {"reference": reference, "language": language, "version": version,
            "live": version == load_language(language).prompt_version, "part": part, "job": job_id,
            "judged_by": next(iter(labels.values()))["by"], "held_out_seen": seen, "counts": dict(counts),
            "errors": found}


# ---- the list the app shows ----

def reference_sets(store: Store) -> dict:
    sets: dict[str, dict] = {}
    for r in store.db.execute("SELECT name, language, by, part, MIN(created_at) AS at, COUNT(*) AS n, "
                              "SUM(unsure) AS unsure FROM reference_labels GROUP BY name, part"):
        entry = sets.setdefault(r["name"], {"name": r["name"], "language": r["language"], "judged_by": r["by"],
                                            "at": r["at"], "posts": 0, "cannot_decide": 0,
                                            "parts": {p: 0 for p in PARTS}})
        entry["parts"][r["part"]] = r["n"]
        entry["posts"] += r["n"]
        entry["cannot_decide"] += r["unsure"] or 0
        entry["at"] = min(entry["at"], r["at"])
    for entry in sets.values():
        entry["job"] = _reference_job(store, entry["name"])
        entry["provenance"] = provenance_of(entry["judged_by"])
        entry["held_out_seen"] = held_out_seen(store, entry["name"]) if entry["parts"]["held_out"] else None
    languages = sorted({e["language"] for e in sets.values()})
    return {"sets": sorted(sets.values(), key=lambda e: (-e["at"], e["name"])),
            "versions": {code: _versions(store, code) for code in languages},
            "live": {code: load_language(code).prompt_version for code in languages}}
