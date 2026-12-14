"""The prompt and language packs.

base.txt is the rules; tail.txt says what to return. Changing either, or the answer shape below, changes
the prompt version: the earlier measurement no longer counts and saved answers are not reused.
A language pack may add notes between them; German adds nothing.

History, all 2026-11-30, on the same 197 posts:
p1  the model did its deliberation inside the reason (up to 3,000+ characters, cut off or 45 s, and that
    monologue was delivered as the explanation); long quotes were often not exact copies.
p2  short quote and short reason. Rejected: it fixed the output but judged worse (caught 84% of antisemitic
    posts against p1's 90%). The long reason had been doing the thinking.
p3  a separate, capped "analysis" field for the thinking, then a short reason after the category. Stopped
    after 20 posts: too slow (median 9.8 s) and no better on them.
p4  the p1 judging prompt unchanged, with caps generous enough not to touch any p1 answer on the 197
    posts. Only when the reason is long does a second, short call rewrite it for delivery. That call gets
    the decided category and cannot change it.

2026-12-03, after the client's first review (docs/IMPROVEMENT_PLAN_2026-12-03_client-feedback.md):
p5  p4 plus the IHRA 11 examples written out, each with its category; "Zionism is racism" under example 7
    (also a TEV survey statement); a target-and-stance check before choosing (a Nazi comparison counts only
    when aimed at Israel, Israelis, Zionists or Jews); hidden antisemitism through "Zionists" or "Israel";
    factual reports of events stay Not Antisemitic; the reason names the IHRA example that decides it.
    Holocaust Denial written out from the IHRA working definition of Holocaust denial and distortion (denial, the
    five forms of distortion, relativization as in the client's guide, what is not denial); a comparison of Israel
    with the Nazis stays Anti-Israel (example 10). Wording of the 11 examples checked against the IHRA PDF.

2026-12-03, after the client's second feedback (German labels were made by the client's AI; wrong Conspiracy and
Holocaust Denial calls):
p6  p5 plus Sharansky's 3D test as the client's guide words it (antisemitic when even one holds); Conspiracy
    Theories only with Jewish plotters shown in the post; Holocaust Denial only about the Holocaust (defending
    Israel against the genocide accusation is not denial; earlier wishes to destroy the Jews may be described);
    an author who defends Jews or Israel, describes the history of hatred of Jews, or mocks blaming Jews opposes
    antisemitism; Jewish origin used to discredit someone is Classical Antisemitism.
p7  p6 checked on 56 rows (2026-12-03); fixes for what it still got wrong: Anti-Israel needs hostility towards
    Israel or Jews (a post defending Israel is not Anti-Israel); irony about blaming Jews, and "the world cares
    only when Israel can be blamed", oppose antisemitism; calling earlier persecution a holocaust to warn, and
    criticising Holocaust teaching, are not denial; a conspiracy without Jews is not Latent Antisemitism either.

2026-12-10, after the client's third feedback (docs/IMPROVEMENT_PLAN_2026-12-10_client-feedback-3.md):
p8  p7 plus: read every claim about Israel or Jews, also allusions; hostility towards Israel counts even when the
    post mainly attacks someone else (item 2397: p7 saw only the German elite); the 3D test as the client defines
    it; the author's own accusation of genocide, ethnic cleansing or apartheid against Israel is demonization
    (owner's decision D1); a boycott of Israel as a whole is a double standard (D2, client: BDS); a Nazi concept
    such as "Lebensraum" applied to Israel is example 10; reporting or quoting stays Not Antisemitic.
    Checked on 120 posts (runs/dev/p8-check-20261210). A second draft that also counted claims where Israel is
    meant but not named did worse (six earlier-feedback posts, item 1078 among them, became antisemitic) and
    was dropped; this text is the first draft.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from .config import PACKAGE
from .taxonomy import CATEGORIES

BASE = (PACKAGE / "prompts" / "base.txt").read_text(encoding="utf-8")
# The shared core (rules for every language) is base.txt; CORE names its current version. A language pack pins
# the core it was checked with. When the core changes, the old text is kept as prompts/core/<name>.txt, so a
# language keeps judging with the core it was checked with until it is checked and released with the new one.
CORE = "p8"
TAIL = (PACKAGE / "prompts" / "tail.txt").read_text(encoding="utf-8")

# Hard caps, enforced by the model server. The prompt asks for much less; reaching a cap means rambling.
CONDENSE = (PACKAGE / "prompts" / "condense.txt").read_text(encoding="utf-8")

# Safety caps only: on the 197 test posts the longest p1 quote was 507 and the longest reason 1,405.
QUOTE_MAX_CHARS = 900
REASON_MAX_CHARS = 1500
# Above this a short explanation is written for delivery. Measured on 31 long reasons: those of 400-600
# characters were clean, only wordy; thinking aloud appeared in longer ones. 600 means a second call on
# about 3% of posts instead of 21%.
CONDENSE_OVER_CHARS = 600
SHORT_REASON_MAX_CHARS = 480

# The order matters: the model writes the fields in this order, so it reasons before it picks a category.
SCHEMA = {
    "type": "object",
    "properties": {
        "quote": {"type": "string", "maxLength": QUOTE_MAX_CHARS},
        "reason": {"type": "string", "maxLength": REASON_MAX_CHARS},
        "category": {"type": "string", "enum": CATEGORIES},
        "unsure": {"type": "boolean"},
    },
    "required": ["quote", "reason", "category", "unsure"],
}

CONDENSE_SCHEMA = {
    "type": "object",
    "properties": {"reason": {"type": "string", "maxLength": SHORT_REASON_MAX_CHARS}},
    "required": ["reason"],
}


def condense_prompt(post: str, category: str, notes: str) -> str:
    # plain replacement: braces inside a post must not be read as placeholders
    return (CONDENSE.replace("{category}", category)
            .replace("{notes}", json.dumps(notes, ensure_ascii=False))
            .replace("{post}", json.dumps(post, ensure_ascii=False)))


@dataclass(frozen=True)
class Language:
    code: str
    name: str
    tested: bool
    evidence: str
    prompt_notes: str
    tested_with: dict | None = None  # model, digest, prompt_version and options the evidence is about
    trust: dict | None = None  # test counts per kind of answer; not part of the prompt
    # Versions the owner released without the full test (each: model, digest, prompt_version, options, on, by,
    # basis). They pass the delivery check; their rows show no test figures, because none were measured.
    released: list | None = None
    core: str = CORE  # the shared core this language was checked with
    base: str = BASE  # that core's text
    notes_label: str = ""  # e.g. "hu1": this language's own notes, version 1; empty when it has none
    # A candidate is a new version of this language's notes under training. It runs only in test rounds, and
    # its results are never delivered: delivery needs the version tested or released (see delivery_allowed).
    candidate: bool = False
    note_files: tuple = ()  # the notes files, in order, for the training log

    def delivery_allowed(self, model: str, digest: str, prompt_version: str, options: dict) -> bool:
        from .checks import matches_test
        return any(matches_test(record, model, digest, prompt_version, options)
                   for record in [self.tested_with, *(self.released or [])])

    @property
    def fixed_part(self) -> str:
        """Everything before the post. Sent alone before each post so the model starts from the same state."""
        return self.base + self.prompt_notes + TAIL

    @property
    def prompt_version(self) -> str:
        # not sort_keys: the field order is part of the prompt
        template = (self.base + self.prompt_notes + TAIL + json.dumps(SCHEMA) + CONDENSE
                    + json.dumps(CONDENSE_SCHEMA) + str(CONDENSE_OVER_CHARS))
        label = f"{self.core}-{self.notes_label}-" if self.notes_label else f"{self.core}-"
        return label + hashlib.sha256(template.encode("utf-8")).hexdigest()[:12]

    def build(self, text: str) -> str:
        return self.base + self.prompt_notes + TAIL + json.dumps(text, ensure_ascii=False)


class UnknownLanguage(Exception):
    pass


def load_language(code: str, candidate: bool = False) -> Language:
    """The language as used in live; with candidate=True, the candidate version under training instead."""
    path = PACKAGE / "languages" / f"{code}.json"
    if not code.isalpha() or not path.is_file():
        known = sorted(p.stem for p in (PACKAGE / "languages").glob("*.json"))
        raise UnknownLanguage(f"No language pack '{code}'. Available: {known}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if candidate:
        if not data.get("candidate"):
            raise UnknownLanguage(f"'{code}' has no candidate version under training")
        # the candidate replaces the layers only; everything about testing and release stays the language's
        data = {**data, "core": data["candidate"].get("core", data.get("core", CORE)),
                "notes": data["candidate"]["notes"], "notes_label": data["candidate"]["notes_label"],
                "prompt_notes": data["candidate"].get("prompt_notes", data.get("prompt_notes", ""))}
    core = data.get("core", CORE)
    base = BASE if core == CORE else (PACKAGE / "prompts" / "core" / f"{core}.txt").read_text(encoding="utf-8")
    # The language's own knowledge: the language layer and the culture layer of its countries, in this order.
    # Each file is a heading line and short paragraphs; it explains meaning and context, never word lists.
    notes = data.get("prompt_notes", "") + "".join(
        "\n" + (PACKAGE / name).read_text(encoding="utf-8").strip() + "\n" for name in data.get("notes", []))
    if notes and not data.get("notes_label"):
        raise ValueError(f"language pack '{code}' has notes but no notes_label")
    return Language(code=data["code"], name=data["name"], tested=bool(data["tested"]),
                    evidence=data.get("evidence", ""), prompt_notes=notes,
                    tested_with=data.get("tested_with"), trust=data.get("trust"),
                    released=data.get("released"), core=core, base=base,
                    notes_label=data.get("notes_label", ""), candidate=candidate,
                    note_files=tuple(data.get("notes", [])))


def language_for_version(code: str, prompt_version: str) -> Language | None:
    """The live, candidate, or historical version of a language matching this prompt version, if available on disk."""
    live = load_language(code)
    if live.prompt_version == prompt_version:
        return live
    try:
        candidate = load_language(code, candidate=True)
        if candidate.prompt_version == prompt_version:
            return candidate
    except UnknownLanguage:
        pass
    path = PACKAGE / "languages" / f"{code}.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    for entry in reversed(data.get("history") or []):
        if entry.get("version") and entry.get("version") != prompt_version:
            continue
        core = entry.get("core", data.get("core", CORE))
        core_path = PACKAGE / "prompts" / "core" / f"{core}.txt"
        if core != CORE and not core_path.is_file():
            continue
        note_files = tuple(entry.get("notes") or [])
        if any(not (PACKAGE / name).is_file() for name in note_files):
            continue
        base = BASE if core == CORE else core_path.read_text(encoding="utf-8")
        notes = entry.get("prompt_notes", data.get("prompt_notes", "")) + "".join(
            "\n" + (PACKAGE / name).read_text(encoding="utf-8").strip() + "\n" for name in note_files
        )
        hist = Language(
            code=data["code"], name=data["name"], tested=bool(data["tested"]),
            evidence=data.get("evidence", ""), prompt_notes=notes,
            tested_with=data.get("tested_with"), trust=data.get("trust"),
            released=data.get("released"), core=core, base=base,
            notes_label=entry.get("notes_label", ""), candidate=False,
            note_files=note_files,
        )
        if hist.prompt_version == prompt_version:
            return hist
    return None


def layer_fingerprints(language: Language) -> dict:
    """What a version is made of, for the training log: the core and each notes file with its sha256."""
    files = {"core": language.core,
             "core_sha256": hashlib.sha256(language.base.encode("utf-8")).hexdigest()[:16]}
    for name in language.note_files:
        text = (PACKAGE / name).read_text(encoding="utf-8")
        files[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return files
