"""Compare the incoming flag with the model's blind answer. Pure code: the model never sees the flag."""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass

from .taxonomy import CLEAN, Flag

CONFIRM, DISPUTE, UNSURE, NO_FLAG, NOT_ASSESSED = "confirm", "dispute", "unsure", "no_flag", "not_assessed"

WE_CLEAN = "their_flag_antisemitic_we_say_clean"
WE_ANTISEMITIC = "their_flag_clean_we_say_antisemitic"
OTHER_CATEGORY = "both_antisemitic_different_category"

_QUOTE_MARKS = "\"'„“”«»‘’‚ "
_AR_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_AR_FOLD = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
})


def _fold_word(word: str) -> str:
    """Fold case plus standard Arabic orthographic variants (alef hamza, taa marbuta, diacritics, tatweel)."""
    return _AR_DIACRITICS.sub("", word.lower()).translate(_AR_FOLD)


def _normalise(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text or "").split()).strip(_QUOTE_MARKS).lower()


def quote_in_post(quote: str, post: str) -> bool:
    """True when the quoted words occur in the post, ignoring spacing, case and surrounding quote marks."""
    needle = _normalise(quote)
    return len(needle) >= 3 and needle in _normalise(post)


JOINED_NOTE = "QUOTE_JOINS_SEPARATE_PASSAGES"
ALIGNED_NOTE = "QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST"

_ELLIPSIS = re.compile(r"\s*[\[(]?\s*(?:\.{3,}|…)\s*[\])]?\s*")
_WORD = re.compile(r"[^\W_]+")
# A change to any of these can turn a statement into its opposite, so it is never treated as spelling.
_NEGATIONS = {
    "nicht", "nichts", "kein", "keine", "keinen", "keinem", "keiner", "keines", "nie", "niemals",
    "ohne", "weder", "not", "no", "never", "nem", "ne", "sem", "soha",
    "لا", "لم", "لن", "ليس", "ليست", "ما", "مش", "مو",
    "pas", "jamais", "aucun", "ni", "sin", "nunca", "nada",
    "нет", "ни", "никогда", "nu", "nici", "niciodata",
}


def _ground_joined(quote: str, post: str) -> tuple[bool, str, str | None]:
    """Verify ellipsis-joined or ellipsis-trimmed passages verbatim in order (with safe per-part alignment).

    Requires >= 4 total words and at least one passage of >= 3 words so trivial 1-word fragments cannot spoof a quote,
    while allowing posts whose own text contains '...' (producing a 1-word adjacent fragment) to pass cleanly.
    """
    raw_parts = [p.strip(_QUOTE_MARKS + ".,;:!?") for p in _ELLIPSIS.split(_normalise(quote))]
    parts = [p for p in raw_parts if p]
    if not parts:
        return False, quote, None
    word_counts = [len(_WORD.findall(p)) for p in parts]
    if len(parts) == 1:
        if quote_in_post(parts[0], post):
            return True, parts[0], ALIGNED_NOTE
        aligned = _aligned_passage(parts[0], post)
        if aligned is not None:
            return True, aligned, ALIGNED_NOTE
        return False, quote, None
    if sum(word_counts) < 4 or max(word_counts) < 3 or any(wc < 1 for wc in word_counts):
        return False, quote, None
    haystack, position = _normalise(post), 0
    rebuilt: list[str] = []
    used_align = False
    for part, wc in zip(parts, word_counts):
        found = haystack.find(part, position)
        if found >= 0:
            rebuilt.append(part)
            position = found + len(part)
            continue
        if wc >= 2:
            aligned = _aligned_passage(part, post, exact_only=(wc < 4))
            if aligned is not None:
                norm_aligned = _normalise(aligned)
                found2 = haystack.find(norm_aligned, position)
                if found2 >= 0:
                    rebuilt.append(aligned)
                    position = found2 + len(norm_aligned)
                    used_align = True
                    continue
        return False, quote, None
    delivered = " ... ".join(rebuilt) if used_align else quote
    return True, delivered, JOINED_NOTE


def _joined_passages(quote: str, post: str) -> bool:
    """Two or more passages in the order the post has them (strict verbatim/aligned)."""
    ok, _, note = _ground_joined(quote, post)
    return ok and note == JOINED_NOTE


def _spelling_variant(quoted: str, written: str) -> bool:
    if quoted in _NEGATIONS or written in _NEGATIONS or not (quoted.isalpha() and written.isalpha()):
        return False
    if min(len(quoted), len(written)) < 4 or abs(len(quoted) - len(written)) > 2:
        return False
    for prefix in ("un", "in", "nicht", "anti", "pro"):
        if quoted == prefix + written or written == prefix + quoted:
            return False
    return difflib.SequenceMatcher(a=quoted, b=written, autojunk=False).ratio() >= 0.8


def _aligned_passage(quote: str, post: str, *, exact_only: bool = False) -> str | None:
    """The post's own passage when the quote differs from it only in punctuation, Arabic orthography, or slight spelling.

    Same number of words, in the same order; exact folded matches (e.g. Arabic alef/taa-marbuta/diacritics or
    hashtag underscores) work from 2 words up, while spelling variants require >= 4 words and at most one word
    in ten (at least one, never more than three). Returns the exact text from the post, which then replaces the model's quote.
    """
    wanted = [_fold_word(w) for w in _WORD.findall(unicodedata.normalize("NFC", quote))]
    wanted = [w for w in wanted if w]
    original = unicodedata.normalize("NFC", post)
    have = [(m, _fold_word(m.group())) for m in _WORD.finditer(original)]
    have = [(m, fw) for m, fw in have if fw]
    min_words = 2 if exact_only else 2
    if len(wanted) < min_words or len(wanted) > len(have):
        return None
    allowed = 0 if (exact_only or len(wanted) < 4) else min(3, max(1, len(wanted) // 10))
    for start in range(len(have) - len(wanted) + 1):
        differences = 0
        for offset, word in enumerate(wanted):
            written = have[start + offset][1]
            if word == written:
                continue
            differences += 1
            if differences > allowed or not _spelling_variant(word, written):
                break
        else:
            return original[have[start][0].start():have[start + len(wanted) - 1][0].end()]
    return None


def ground_quote(quote: str, post: str) -> tuple[bool, str, str | None]:
    """(is the quote backed by the post, the quote to deliver, a note when it was not a plain exact copy)."""
    if quote_in_post(quote, post):
        return True, quote, None
    ok, delivered, note = _ground_joined(quote, post)
    if ok:
        return True, delivered, note
    passage = _aligned_passage(quote, post)
    if passage is not None:
        return True, passage, ALIGNED_NOTE
    return False, quote, None


LABEL_NOTE = "QUOTE_IGNORES_COPIED_HASHTAG_LABEL"
# Text copied from LinkedIn carries a screen-reader label on its own line before each hashtag
# ("hashtag\n#Name"). Readers do not see it as part of the post and the model leaves it out when it quotes.
# Only this exact shape is ignored: in "unter dem Hashtag #Name" the word is the author's own and counts.
_HASHTAG_LABEL = re.compile(r"\bhashtag[ \t]*\r?\n\s*(?=#)")


def ground_in_post(quote: str, post: str) -> tuple[bool, str, tuple[str, ...]]:
    """ground_quote on the post as stored and, only if that fails, on the post without copied labels."""
    found, delivered, note = ground_quote(quote, post)
    notes = (note,) if note else ()
    if not found:
        shown = _HASHTAG_LABEL.sub("", post)
        if shown != post:
            found_shown, delivered_shown, note = ground_quote(_HASHTAG_LABEL.sub("", quote), shown)
            if found_shown:
                return True, delivered_shown, ((note,) if note else ()) + (LABEL_NOTE,)
    return found, delivered, notes


@dataclass(frozen=True)
class Verdict:
    verdict: str
    dispute_type: str | None
    comparison: str | None  # how the categories compare, kept even when the verdict is "unsure"
    quote_found: bool | None
    codes: tuple[str, ...]
    quote: str = ""  # the quote to deliver: the model's, or the post's own text when aligned


def _compare(theirs: str, ours: str) -> str:
    if theirs == ours:
        return "same_category"
    if theirs == CLEAN:
        return WE_ANTISEMITIC
    if ours == CLEAN:
        return WE_CLEAN
    return OTHER_CATEGORY


def decide(flag: Flag, answer: dict, post: str) -> Verdict:
    codes: list[str] = []
    if flag.note:
        codes.append(flag.note)
    found, quote, quote_notes = ground_in_post(answer["quote"], post)
    codes.extend(quote_notes)
    if "analysis" in answer:
        codes.append("EXPLANATION_SHORTENED_FROM_LONG_REASONING")
    comparison = _compare(flag.category, answer["category"]) if flag.status == "ok" else None
    doubts = []
    if answer["unsure"]:
        doubts.append("MODEL_UNSURE")
    if not found:
        doubts.append("QUOTE_NOT_FOUND_IN_POST")
    if flag.status == "unrecognised":
        doubts.append("THEIR_FLAG_NOT_RECOGNISED")
    codes += doubts

    if flag.status == "blank":
        return Verdict(NO_FLAG, None, None, found, tuple(codes), quote)
    if doubts:
        return Verdict(UNSURE, None, comparison, found, tuple(codes), quote)
    if comparison == "same_category":
        return Verdict(CONFIRM, None, comparison, found, tuple(codes), quote)
    return Verdict(DISPUTE, comparison, comparison, found, tuple(codes), quote)
