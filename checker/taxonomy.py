"""The seven APL categories and how an incoming flag is read."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

CLEAN = "Not Antisemitic"
CATEGORIES = [CLEAN, "Anti-Israel", "Anti-Judaism", "Holocaust Denial", "Classical Antisemitism",
              "Latent Antisemitism", "Conspiracy Theories"]

OLD_NAME_NOTE = "INCOMING_USES_OLD_NAME_STRUCTURAL"


def _key(value: str) -> str:
    """Lower-case letters and digits only, accents removed, so spelling variants collapse."""
    decomposed = unicodedata.normalize("NFKD", value.lower())
    return "".join(ch for ch in decomposed if ch.isalnum())


_ALIASES = {
    CLEAN: ["Not Antisemitic", "Not Antisemetic", "Non Antisemitic", "Not Antiszemita", "Nem antiszemita"],
    "Anti-Israel": ["Anti-Israel", "Anti-Israel antisemitism", "Izrael-ellenes antiszemitizmus", "Izrael-ellenes"],
    "Anti-Judaism": ["Anti-Judaism", "Antijudaizmus"],
    "Holocaust Denial": ["Holocaust Denial", "Holokauszttagadás", "Holocaust Minimisation",
                         "Holocaust Minimization", "Holocaust Relativization"],
    "Classical Antisemitism": ["Classical Antisemitism", "Classical Antisemitic", "Classical",
                               "Klasszikus antiszemitizmus", "Klasszikus"],
    "Latent Antisemitism": ["Latent Antisemitism", "Latent", "Látens antiszemitizmus", "Látens"],
    "Conspiracy Theories": ["Conspiracy Theories", "Conspiracy Theory",
                            "Conspiracy-theory-based antisemitism", "Összeesküvés-elmélet-alapú",
                            "Összeesküvés-elmélet-alapú antiszemitizmus"],
}
_LOOKUP = {_key(alias): category for category, aliases in _ALIASES.items() for alias in aliases}
# The APL guide of 2026-11-19 renamed Structural to Latent and rewrote its description. The old name is
# compared as Latent, and every such row carries a note, because the two descriptions are not identical.
_OLD_NAMES = {_key("Structural Antisemitism"), _key("Structural")}


@dataclass(frozen=True)
class Flag:
    status: str  # "ok" | "blank" | "unrecognised"
    category: str | None
    note: str | None = None


def read_flag(raw: object) -> Flag:
    text = "" if raw is None else str(raw).strip()
    if not text:
        return Flag("blank", None)
    key = _key(text)
    if key in _OLD_NAMES:
        return Flag("ok", "Latent Antisemitism", OLD_NAME_NOTE)
    category = _LOOKUP.get(key)
    if category is None:
        return Flag("unrecognised", None)
    return Flag("ok", category)
