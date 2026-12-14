"""Pause that survives a reboot, and the safeguard that stops the line when batch after batch goes wrong."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import time
from pathlib import Path

from .config import Settings
from .store import Store

log = logging.getLogger("checker")


def pause_path(settings: Settings) -> Path:
    return settings.data_dir / "PAUSE"


def read_pause(settings: Settings) -> dict | None:
    """The pause in force, or None. It is a file, so a restart or reboot does not lose it."""
    try:
        text = pause_path(settings).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError):
        return {"by": "unknown", "reason": "the pause file cannot be read", "at": 0}
    try:
        data = json.loads(text)
        return {"by": str(data["by"]), "reason": str(data["reason"]), "at": int(data["at"])}
    except (ValueError, KeyError, TypeError):
        # a file made by hand still pauses: stopping by mistake is safer than running by mistake
        return {"by": "unknown", "reason": text.strip()[:300], "at": 0}


def pause(settings: Settings, reason: str, by: str = "owner") -> dict:
    """Pause after the row in progress. An earlier pause and its reason are kept."""
    existing = read_pause(settings)
    if existing:
        return existing
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    data = {"by": by, "reason": reason, "at": int(time.time())}
    partial = pause_path(settings).with_suffix(".partial")
    partial.write_text(json.dumps(data), encoding="utf-8")
    os.replace(partial, pause_path(settings))
    return data


def resume(settings: Settings, store: Store) -> bool:
    """Lift the pause. This also restarts the count of bad batches."""
    existed = pause_path(settings).exists()
    store.event("resumed")
    pause_path(settings).unlink(missing_ok=True)
    return existed


def language_pause_path(settings: Settings) -> Path:
    return settings.data_dir / "PAUSED_LANGUAGES.json"


def paused_languages(settings: Settings) -> dict[str, dict]:
    """Languages whose rounds wait, e.g. {"de": {"by", "reason", "at"}}. Other languages go on.

    A paused language's started round stops after the row in progress and continues where it stopped once
    the language is resumed; nothing is lost. An unreadable file pauses every language ("*"): stopping by
    mistake is safer than running by mistake.
    """
    try:
        data = json.loads(language_pause_path(settings).read_text(encoding="utf-8"))
        return {str(code): {"by": str(v["by"]), "reason": str(v["reason"]), "at": int(v["at"])}
                for code, v in data.items()}
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, ValueError, KeyError, TypeError, AttributeError):
        return {"*": {"by": "unknown", "reason": "the language pause file cannot be read", "at": 0}}


def _write_language_pauses(settings: Settings, data: dict) -> None:
    path = language_pause_path(settings)
    if not data:
        path.unlink(missing_ok=True)
        return
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(partial, path)


def pause_language(settings: Settings, code: str, reason: str, by: str = "owner") -> dict:
    """Pause one language. An earlier pause of it and its reason are kept."""
    data = {k: v for k, v in paused_languages(settings).items() if k != "*"}
    if code not in data:
        data[code] = {"by": by, "reason": reason, "at": int(time.time())}
        _write_language_pauses(settings, data)
    return data[code]


def resume_language(settings: Settings, code: str) -> bool:
    data = {k: v for k, v in paused_languages(settings).items() if k != "*"}
    existed = data.pop(code, None) is not None
    _write_language_pauses(settings, data)
    return existed


def bad_batches_in_a_row(store: Store) -> list[str]:
    """Batches stopped early or blocked since the last accepted one or the last resume, newest first.

    A held batch does not count: its file is kept back for review and nothing piles up, so the worker goes on
    with the next batch (2026-12-10: a stop plus one held batch paused {spot} from 4 to 7 December)."""
    events = store.db.execute(
        "SELECT kind, ref, detail FROM events WHERE kind IN ('report','stopped_early','resumed') "
        "OR (kind='round_status' AND detail='blocked') ORDER BY id DESC")
    bad: list[str] = []
    for event in events:
        if event["kind"] == "resumed" or (event["kind"] == "report" and event["detail"] == "passed=True"):
            break
        if event["kind"] == "report":
            # A healthy batch held only because its language/version awaits release resets the streak too.
            rep = store.db.execute(
                "SELECT report_json FROM reports WHERE round_id=? ORDER BY id DESC LIMIT 1",
                (event["ref"],),
            ).fetchone()
            if rep is not None:
                from . import checks
                report = json.loads(rep[0])
                if checks.held_reasons(report.get("checks") or [])[1] == "release":
                    break
            continue
        if event["kind"] == "round_status" and store.db.execute(
                "SELECT 1 FROM events WHERE kind='replaced' AND ref=?", (event["ref"],)).fetchone():
            continue  # retired on purpose because a new version replaced it, not a failure
        batch_id = event["ref"].rsplit("-r", 1)[0]
        if batch_id not in bad:
            bad.append(batch_id)
    return bad


def notify(title: str, message: str) -> None:
    """A macOS notification. The texts are passed as arguments, never pasted into the script."""
    script = ["-e", "on run argv", "-e", "display notification (item 1 of argv) with title (item 2 of argv)",
              "-e", "end run"]
    try:
        subprocess.run(["/usr/bin/osascript", *script, message[:200], title[:80]], capture_output=True,
                       timeout=10)
    except (OSError, subprocess.SubprocessError):
        log.warning("could not show a notification")
