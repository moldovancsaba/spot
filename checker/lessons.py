"""Lessons as data and local candidate note drafting (UI review 2026-12-11, step 5.7).

- `record_lesson`: compares two versions against a reference set's practice part, pairs the exact note-line
  diff (added/removed lines) with which error IDs were fixed vs regressed, stores the lesson in SQLite, and
  logs it. Never opens an unseen held-out part.
- `list_lessons`: returns recorded lessons newest first.
- `draft_suggestions`: asks {spot}'s own local loopback model for candidate note-line proposals based on
  practice errors and past lessons. Suggestions are clearly marked as proposals for the owner to review and
  save; nothing is auto-applied or auto-promoted, and no outside service is ever called.
"""

from __future__ import annotations

import difflib
import json
import time

from . import feedback, prompt
from .config import Settings
from .prompt import UnknownLanguage, load_language
from .store import Store

DRAFT_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string", "maxLength": 400},
        "suggestions": {
            "type": "array",
            "maxItems": 4,
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["add", "replace", "remove"]},
                    "file": {"type": "string", "maxLength": 120},
                    "proposed_line": {"type": "string", "maxLength": 600},
                    "why": {"type": "string", "maxLength": 400},
                    "targets_errors": {
                        "type": "array",
                        "maxItems": 12,
                        "items": {"type": "string", "maxLength": 40},
                    },
                },
                "required": ["action", "file", "proposed_line", "why", "targets_errors"],
            },
        },
    },
    "required": ["summary", "suggestions"],
}


def _note_files_for_version(code: str, version: str) -> list[str]:
    """Find the note file paths belonging to a prompt_version (live, candidate, or history)."""
    path = prompt.PACKAGE / "languages" / f"{code}.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    live = load_language(code)
    if version == live.prompt_version or version == live.notes_label:
        return list(live.note_files)
    if data.get("candidate"):
        try:
            cand = load_language(code, candidate=True)
            if version == cand.prompt_version or version == cand.notes_label:
                return list(cand.note_files)
        except Exception:  # noqa: BLE001
            pass
    for h in reversed(data.get("history") or []):
        if version in (h.get("version"), h.get("notes_label")):
            return list(h.get("notes") or [])
    return []


def _note_line_diff(code: str, from_version: str, to_version: str) -> tuple[list[str], list[str]]:
    """Return (added_lines, removed_lines) across the two versions' note files."""
    old_files = _note_files_for_version(code, from_version)
    new_files = _note_files_for_version(code, to_version)
    old_lines: list[str] = []
    for rel in old_files:
        p = prompt.PACKAGE / rel
        if p.is_file():
            old_lines.extend(line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
    new_lines: list[str] = []
    for rel in new_files:
        p = prompt.PACKAGE / rel
        if p.is_file():
            new_lines.extend(line.strip() for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
    added, removed = [], []
    for line in difflib.unified_diff(old_lines, new_lines, lineterm="", n=0):
        if line.startswith("+++") or line.startswith("---") or line.startswith("@@"):
            continue
        if line.startswith("+"):
            added.append(line[1:])
        elif line.startswith("-"):
            removed.append(line[1:])
    return added, removed


def _lesson_row(row) -> dict:
    return {
        "lesson_id": row["lesson_id"],
        "language": row["language"],
        "reference": row["reference"],
        "from_version": row["from_version"],
        "to_version": row["to_version"],
        "added_lines": json.loads(row["added_lines_json"]),
        "removed_lines": json.loads(row["removed_lines_json"]),
        "fixed_ids": json.loads(row["fixed_ids_json"]),
        "regressed_ids": json.loads(row["regressed_ids_json"]),
        "unchanged_count": row["unchanged_count"],
        "net_delta": row["net_delta"],
        "verdict": row["verdict"],
        "summary": row["summary"],
        "created_at": row["created_at"],
        "by": row["by"],
    }


def record_lesson(store: Store, settings: Settings, code: str, reference: str, from_version: str, to_version: str,
                  *, part: str = "practice", by: str = "owner") -> dict:
    """Compare two versions' errors on a reference set's practice part and record which note lines helped or hurt."""
    if part != "practice":
        raise ValueError("Lessons are recorded from the 'practice' part only, so held-out sets stay unseen")
    load_language(code)
    before = feedback.errors(store, settings, reference, from_version, part="practice", by=by, with_text=False)
    after = feedback.errors(store, settings, reference, to_version, part="practice", by=by, with_text=False)
    if before["language"] != code or after["language"] != code:
        raise ValueError(f"Reference '{reference}' is for '{before['language']}', not '{code}'")

    v_from, v_to = before["version"], after["version"]
    before_map = {e["item_id"]: e["kind"] for e in before["errors"]}
    after_map = {e["item_id"]: e["kind"] for e in after["errors"]}

    # Restrict to practice items answered by BOTH versions so missing rows don't masquerade as fixes
    labels = store.reference(reference)
    practice_ids = [i for i, x in labels.items() if x["part"] == "practice" and not x["unsure"]]
    answered_from = _answered_items(store, code, v_from, practice_ids)
    answered_to = _answered_items(store, code, v_to, practice_ids)
    shared = answered_from & answered_to

    fixed = sorted(i for i in shared if i in before_map and i not in after_map)
    regressed = sorted(i for i in shared if i not in before_map and i in after_map)
    unchanged = sum(1 for i in shared if i in before_map and i in after_map)
    net = len(fixed) - len(regressed)

    if net > 0 and (len(regressed) == 0 or net >= 2):
        verdict = "helped"
    elif net < 0:
        verdict = "hurt"
    elif fixed or regressed:
        verdict = "mixed"
    else:
        verdict = "neutral"

    added, removed = _note_line_diff(code, v_from, v_to)
    summary = (f"{v_from} -> {v_to} on '{reference}' practice ({len(shared)} shared sure posts): "
               f"{verdict} (fixed {len(fixed)}, regressed {len(regressed)}, unchanged {unchanged}, net {net:+d}; "
               f"+{len(added)}/-{len(removed)} note line(s))")
    now = int(time.time())
    lesson_id = f"les-{code}-{now}-{v_to[-6:]}"
    with store.transaction() as db:
        db.execute(
            "INSERT OR REPLACE INTO lessons(lesson_id, language, reference, from_version, to_version, "
            "added_lines_json, removed_lines_json, fixed_ids_json, regressed_ids_json, unchanged_count, "
            "net_delta, verdict, summary, created_at, by) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (lesson_id, code, reference, v_from, v_to,
             json.dumps(added, ensure_ascii=False), json.dumps(removed, ensure_ascii=False),
             json.dumps(fixed, ensure_ascii=False), json.dumps(regressed, ensure_ascii=False),
             unchanged, net, verdict, summary, now, by),
        )
    jid = store.journal_add(
        "lesson", summary, by=by, language=code, version=v_to,
        details={"lesson_id": lesson_id, "reference": reference, "from": v_from, "to": v_to,
                 "fixed": len(fixed), "regressed": len(regressed), "unchanged": unchanged,
                 "net_delta": net, "verdict": verdict, "added_lines": len(added), "removed_lines": len(removed)},
    )
    out = _lesson_row(store.db.execute("SELECT * FROM lessons WHERE lesson_id=?", (lesson_id,)).fetchone())
    out["journal"] = jid
    return out


def _answered_items(store: Store, code: str, prompt_version: str, item_ids: list[str]) -> set[str]:
    if not item_ids:
        return set()
    wanted = set(item_ids)
    rows = store.db.execute(
        "SELECT DISTINCT w.item_id FROM results r JOIN rounds o USING(round_id) JOIN batches b ON b.batch_id=r.batch_id "
        "JOIN rows w ON w.batch_id=r.batch_id AND w.row_no=r.row_no "
        "WHERE b.language=? AND o.prompt_version=? AND r.category IS NOT NULL",
        (code, prompt_version))
    return {str(r[0]).strip() for r in rows if str(r[0]).strip() in wanted}


def list_lessons(store: Store, *, language: str | None = None, limit: int = 50) -> list[dict]:
    if language:
        rows = store.db.execute(
            "SELECT * FROM lessons WHERE language=? ORDER BY created_at DESC, lesson_id DESC LIMIT ?",
            (language, limit)).fetchall()
    else:
        rows = store.db.execute(
            "SELECT * FROM lessons ORDER BY created_at DESC, lesson_id DESC LIMIT ?",
            (limit,)).fetchall()
    return [_lesson_row(r) for r in rows]


# ---- local candidate draft (uses {spot}'s own loopback OllamaModel; zero outside services) ----

def draft_suggestions(store: Store, settings: Settings, model, code: str, reference: str, *,
                      version: str = "live", target_file: str | None = None,
                      max_errors: int = 12, by: str = "owner") -> dict:
    """Ask {spot}'s own local model to suggest note-line edits from practice errors and past lessons.

    Never edits files or promotes anything; every returned item is a suggestion awaiting owner approval.
    """
    live = load_language(code)
    try:
        cand = load_language(code, candidate=True)
        active_files = list(cand.note_files)
        base_label = cand.notes_label
    except UnknownLanguage:
        cand = None
        active_files = list(live.note_files)
        base_label = live.notes_label

    if target_file:
        chosen_files = [target_file]
    elif active_files:
        chosen_files = active_files
    else:
        chosen_files = [f"languages/{code}.language.{base_label or (code + '1')}.txt"]

    err_data = feedback.errors(store, settings, reference, version, part="practice", by=by, with_text=False)
    if err_data["language"] != code:
        raise ValueError(f"Reference '{reference}' is for '{err_data['language']}', not '{code}'")
    practice_errors = err_data["errors"][:max(1, min(max_errors, 25))]
    if not practice_errors:
        raise ValueError(f"No practice errors found for {err_data['version']} against '{reference}'")

    notes_blocks = []
    for rel in chosen_files:
        p = prompt.PACKAGE / rel
        text = p.read_text(encoding="utf-8") if p.is_file() else "(new note file)"
        notes_blocks.append(f"=== FILE: {rel} ===\n{text[:3500]}")

    past = list_lessons(store, language=code, limit=6)
    lessons_block = "\n".join(
        f"- [{l['verdict'].upper()} net {l['net_delta']:+d}] {l['summary']} | added: {l['added_lines'][:2]} | removed: {l['removed_lines'][:2]}"
        for l in past
    ) or "(no recorded lessons yet)"

    # Summarize practice errors without leaking raw client posts: only IDs, categories, SPOT reasons, reference notes
    err_lines = []
    for e in practice_errors:
        err_lines.append(
            f"- ID {e['item_id']} [{e['kind']}]: SPOT={e['spot']['category']} (unsure={e['spot']['unsure']}); "
            f"Reference={e['reference']['category']}; SPOT reason: {e['spot']['reason'][:220]}; "
            f"Reference note: {(e['reference']['note'] or 'none')[:160]}"
        )

    draft_prompt = (
        f"You are helping the owner of {{spot}} improve its {live.name} ({code}) judging notes.\n"
        "Rules for good note lines:\n"
        "- Explain meaning, local context, idioms, irony, or reporting stance — NEVER propose keyword lists.\n"
        "- Keep each proposed line concise (1-3 sentences), concrete, and compatible with the IHRA definition.\n"
        "- Do not repeat rules that already exist in the note files.\n"
        "- Learn from past lessons: avoid changes similar to lessons marked HURT.\n"
        "- Propose at most 4 targeted suggestions for the owner to review.\n\n"
        f"ALLOWED TARGET FILES: {json.dumps(chosen_files)}\n\n"
        "CURRENT NOTE FILES:\n" + "\n\n".join(notes_blocks) + "\n\n"
        "PAST LESSONS:\n" + lessons_block + "\n\n"
        f"PRACTICE ERRORS ({len(practice_errors)} shown of {len(err_data['errors'])} total, "
        f"version {err_data['version']} vs '{reference}'):\n" + "\n".join(err_lines) + "\n\n"
        "Return JSON matching the schema with 'summary' and 'suggestions'."
    )

    parsed, seconds = model.suggest_json(draft_prompt, DRAFT_SCHEMA)
    suggestions = []
    for s in parsed.get("suggestions") or []:
        if not isinstance(s, dict):
            continue
        target = s.get("file") if s.get("file") in chosen_files else chosen_files[0]
        suggestions.append({
            "action": s.get("action", "add"),
            "file": target,
            "proposed_line": str(s.get("proposed_line", "")).strip(),
            "why": str(s.get("why", "")).strip(),
            "targets_errors": [str(x) for x in (s.get("targets_errors") or [])],
            "suggestion": True,
        })
    result = {
        "language": code,
        "reference": reference,
        "analyzed_version": err_data["version"],
        "model": model.name,
        "local_only": True,
        "requires_owner_approval": True,
        "seconds": round(seconds, 1),
        "errors_analyzed": len(practice_errors),
        "lessons_used": len(past),
        "summary": str(parsed.get("summary", "")).strip(),
        "suggestions": suggestions,
    }
    jid = store.journal_add(
        "candidate_draft",
        f"{live.name}: local model ({model.name}) drafted {len(suggestions)} note suggestion(s) from "
        f"{len(practice_errors)} practice errors of '{reference}' ({result['seconds']} s; awaiting owner approval)",
        by=by, language=code, version=cand.prompt_version if cand else live.prompt_version,
        details={"reference": reference, "analyzed_version": err_data["version"], "model": model.name,
                 "suggestions": len(suggestions), "seconds": result["seconds"], "lessons_used": len(past)},
    )
    result["journal"] = jid
    return result
