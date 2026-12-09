"""Local Index-Translate Q4 text translation service.

One llama-server process is kept alive and reused for every dictation cycle.
The runtime is the small Vulkan-capable llama.cpp binary (about 39 MB) rather
than the 1.5 GB CUDA bundle; on a compatible GPU the driver already provides
Vulkan, so there is no first-run download and no popup.

Failures are deliberately non-fatal: a broken translation setup must never
block or corrupt dictation. The original text is returned and the error is
logged with the runtime log tail available in the translation work dir.
"""

from __future__ import annotations

import atexit
import contextlib
import json
import logging
import re
import threading
import time
import unicodedata
import weakref
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from voice_typer.server import i18n
from voice_typer.server._paths import config_dir
from voice_typer.server.branding import APP_NAME
from voice_typer.server.translation import paths as translation_paths
from voice_typer.server.translation.catalogue import (
    TRANSLATION_TARGETS,
    normalize_language_code,
    resolve_spec,
)
from voice_typer.server.translation.chat_template import CHAT_TEMPLATE
from voice_typer.server.translation.chunking import (
    CONTEXT_TOKENS,
    MAX_OUTPUT_TOKENS,
    SAFE_INPUT_TOKENS,
    estimate_tokens,
    group_chunks,
    join_translations,
    output_input_token_budget,
    sentence_chunks_for_output_budget,
)
from voice_typer.server.translation.preservation import protect_spans, restore_spans
from voice_typer.server.translation.prompt import build_user_prompt, needs_translation
from voice_typer.server.translation.runtime_diagnostics import summarize_llama_startup_log
from voice_typer.server.tts.runtime_server import RuntimeServer, RuntimeSpec

log = logging.getLogger(__name__)

_ALIAS = "lausu-translate"
_REQUEST_TIMEOUT_S = 120.0
# Dev-only 13g seam: previous-chunk context is capped and marker-free before it
# ever reaches the single chunk-request prompt builder. Not a user setting.
_CHUNK_CONTEXT_CAP_TOKENS = 256
_CHUNK_CONTEXT_PROMPT_VERSION = "chunk-context-13g-v1"
_CHUNK_CONTEXT_MARKER_RE = re.compile(r"\u27e6VT\d+\u27e7")
# Round 13e: the bundled llama-server can serve four unified-KV slots at
# 4096 tokens each. A three-worker bench on identical product request payloads
# was 1.55-1.66x faster with no output-cap or RSS regression, so grouped Stage B
# work may use up to four slots. One request still gets one 4096-token slot.
_SLOT_COUNT = 4
_CTX_PER_SLOT = CONTEXT_TOKENS
_TOTAL_CTX = _SLOT_COUNT * _CTX_PER_SLOT
# A truncated answer is retried at half the input budget, at most this many
# times. 2176 -> 1088 -> 544 -> 272 input tokens; a group that still hits the
# output cap after that is a real failure, not something to deliver cut off.
_MAX_TRUNCATION_RETRIES = 3
_MIN_RETRY_INPUT_TOKENS = 256
# A 2B local model can latch onto the marker-preservation suffix and answer
# with the marker list instead of translating. Treat that as a failed decode.
_SUSPICIOUS_OUTPUT_PHRASES = (
    "bracketed markers",
    "preserve these exact tokens",
    "here are the elements",
)
_MARKERS_ONLY_RE = re.compile(r"^(?:\s|\d|[.,:;]|⟦VT\d+⟧)+$")


# A suspicious phrase is an echo signature when it opens the answer's FIRST
# sentence (the observed degenerate answers start with the phrase, then list
# markers instead of translating). Real prose after that preamble sentence
# does not rescue it: the retry ladder re-asks at a smaller size. The same
# words in a later sentence, or deep inside a long first sentence past the
# lead bound, are ordinary translated content. The 240-char bound is kept
# only as a phrase-START bound inside the first sentence: every observed
# echo opened at index 0, while legitimate quoted phrases sit mid-prose.
_ECHO_LEAD_CHARS = 240
_SENTENCE_END_MARKS = ".!?\n"


def _implausibility_kind(result: str) -> str | None:
    """Fixed-vocabulary rejection branch for one model answer, or ``None``.

    ``kind`` values stay under 20 chars and carry no answer text, so the log
    line survives the SEC-003 redactor (a bare 20+ char word would print
    as ``***``).
    """
    stripped = result.strip()
    if not stripped:
        return "empty"
    if _MARKERS_ONLY_RE.match(stripped):
        return "markers"
    lowered = stripped.lower()
    # First sentence ends at the EARLIEST terminator of any kind.
    ends = [lowered.find(mark) for mark in _SENTENCE_END_MARKS]
    first_sentence_end = min((end for end in ends if end >= 0), default=len(lowered))
    for phrase in _SUSPICIOUS_OUTPUT_PHRASES:
        index = lowered.find(phrase)
        if index < 0:
            continue
        if index <= first_sentence_end and index < _ECHO_LEAD_CHARS:
            return "phrase"
    return None


def _plausible_translation(result: str) -> bool:
    """Cheap sanity check before a model answer becomes a delivered dictation.

    Length ratios are NOT used: a terse but correct translation is legitimate,
    and test doubles / real short answers would be rejected. The failure mode
    observed in history row 587 has a distinct signature: the model echoes the
    marker-preservation instruction or returns only the protected numbers.
    """
    return _implausibility_kind(result) is None


def _nonnegative_token_count(value: object) -> int | None:
    """Accept real non-negative integer usage counts, excluding JSON booleans."""
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        return None
    return value


def _nonnegative_rate(value: object) -> float | None:
    """Accept a real non-negative per-second rate from the server ``timings``.

    llama.cpp reports ``prompt_per_second`` / ``predicted_per_second`` there;
    a missing object (older builds) or a malformed value answers ``None`` so
    the log prints ``none`` instead of a fabricated number.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    rate = float(value)
    if rate < 0 or rate != rate:  # NaN-safe
        return None
    return rate


def _fmt_rate(value: float | None) -> str:
    """Format an optional rate for a log line without inventing a number."""
    return "none" if value is None else f"{value:.1f}"


def _cap_chunk_context(
    source: str,
    translation: str,
    *,
    cap_tokens: int = _CHUNK_CONTEXT_CAP_TOKENS,
) -> tuple[str, str]:
    """Strip protected markers and keep the newest end under a token cap."""
    clean_source = _CHUNK_CONTEXT_MARKER_RE.sub("", source).strip()
    clean_translation = _CHUNK_CONTEXT_MARKER_RE.sub("", translation).strip()
    while estimate_tokens(clean_source) + estimate_tokens(clean_translation) > cap_tokens:
        if len(clean_source) >= len(clean_translation) and clean_source:
            clean_source = clean_source[len(clean_source) // 4 :]
        elif clean_translation:
            clean_translation = clean_translation[len(clean_translation) // 4 :]
        else:
            break
    return clean_source, clean_translation


def _build_chunk_context_block(
    source: str,
    translation: str,
    *,
    cap_tokens: int = _CHUNK_CONTEXT_CAP_TOKENS,
) -> str:
    """Build read-only previous-chunk context for the dev 13g variants.

    Protected-span markers never leave their own chunk. The cap keeps the
    newest end of each side, so a long previous chunk cannot crowd out the
    text that is actually being translated.
    """
    clean_source, clean_translation = _cap_chunk_context(source, translation, cap_tokens=cap_tokens)
    if not clean_source and not clean_translation:
        return ""
    return (
        "Previous segment context (context only, do not translate or repeat):\n"
        f"SOURCE: {clean_source}\nTRANSLATION: {clean_translation}\n\n"
    )


def _chunk_context_echoed(answer: str, source: str, translation: str) -> bool:
    """Detect a chunk answer that copied the tail of its read-only context."""
    clean = _CHUNK_CONTEXT_MARKER_RE.sub("", answer)
    for value in (source, translation):
        clean_value = _CHUNK_CONTEXT_MARKER_RE.sub("", value).strip()
        if len(clean_value) >= 12 and clean_value[-12:] in clean:
            return True
    return False


def _normal_digits(text: str) -> str:
    """Digit sequence with Arabic-Indic and Extended Arabic digits normalised."""
    return "".join(str(unicodedata.digit(char)) for char in text if char.isdigit())


# Number words recognised by the digit guard, so a faithful digit<->word
# rendering is not rejected while a changed/dropped/invented number still is.
# Categories drive phrase parsing: unit (1-9), teen (10-19), tens, hundred, scale.
_EN_NUMBER_WORDS: dict[str, tuple[int, str]] = {
    "zero": (0, "unit"), "one": (1, "unit"), "two": (2, "unit"), "three": (3, "unit"),
    "four": (4, "unit"), "five": (5, "unit"), "six": (6, "unit"), "seven": (7, "unit"),
    "eight": (8, "unit"), "nine": (9, "unit"), "ten": (10, "teen"), "eleven": (11, "teen"),
    "twelve": (12, "teen"), "thirteen": (13, "teen"), "fourteen": (14, "teen"),
    "fifteen": (15, "teen"), "sixteen": (16, "teen"), "seventeen": (17, "teen"),
    "eighteen": (18, "teen"), "nineteen": (19, "teen"), "twenty": (20, "tens"),
    "thirty": (30, "tens"), "forty": (40, "tens"), "fifty": (50, "tens"), "sixty": (60, "tens"),
    "seventy": (70, "tens"), "eighty": (80, "tens"), "ninety": (90, "tens"),
    "hundred": (100, "hundred"), "thousand": (1000, "scale"), "million": (1000000, "scale"),
    "first": (1, "unit"), "second": (2, "unit"), "third": (3, "unit"), "fourth": (4, "unit"),
    "fifth": (5, "unit"), "sixth": (6, "unit"), "seventh": (7, "unit"), "eighth": (8, "unit"),
    "ninth": (9, "unit"), "tenth": (10, "teen"), "eleventh": (11, "teen"), "twelfth": (12, "teen"),
    "thirteenth": (13, "teen"), "fourteenth": (14, "teen"), "fifteenth": (15, "teen"),
    "sixteenth": (16, "teen"), "seventeenth": (17, "teen"), "eighteenth": (18, "teen"),
    "nineteenth": (19, "teen"), "twentieth": (20, "tens"), "thirtieth": (30, "tens"),
    "fortieth": (40, "tens"), "fiftieth": (50, "tens"), "sixtieth": (60, "tens"),
    "seventieth": (70, "tens"), "eightieth": (80, "tens"), "ninetieth": (90, "tens"),
    "hundredth": (100, "hundred"), "thousandth": (1000, "scale"), "twice": (2, "unit"),
}
_AR_NUMBER_WORDS: dict[str, tuple[int, str]] = {
    "صفر": (0, "unit"), "واحد": (1, "unit"), "واحدة": (1, "unit"), "احد": (1, "unit"),
    "أحد": (1, "unit"), "إحدى": (1, "unit"), "احدى": (1, "unit"), "أول": (1, "unit"),
    "أولى": (1, "unit"), "اثنان": (2, "unit"), "اثنين": (2, "unit"), "اتنين": (2, "unit"),
    "اثنتان": (2, "unit"), "اثنتين": (2, "unit"), "اثنا": (2, "unit"), "ثاني": (2, "unit"),
    "ثانية": (2, "unit"), "ثلاثة": (3, "unit"), "تلاتة": (3, "unit"), "ثلاث": (3, "unit"),
    "ثالث": (3, "unit"), "ثالثة": (3, "unit"), "أربعة": (4, "unit"), "اربعة": (4, "unit"),
    "أربع": (4, "unit"), "رابع": (4, "unit"), "رابعة": (4, "unit"), "خمسة": (5, "unit"),
    "خمس": (5, "unit"), "خامس": (5, "unit"), "خامسة": (5, "unit"), "ستة": (6, "unit"),
    "ست": (6, "unit"), "سادس": (6, "unit"), "سادسة": (6, "unit"), "سبعة": (7, "unit"),
    "سبع": (7, "unit"), "سابع": (7, "unit"), "سابعة": (7, "unit"), "ثمانية": (8, "unit"),
    "ثمان": (8, "unit"), "تمانية": (8, "unit"), "تمنية": (8, "unit"), "ثامن": (8, "unit"),
    "ثامنة": (8, "unit"), "تسعة": (9, "unit"), "تسع": (9, "unit"), "تاسع": (9, "unit"),
    "تاسعة": (9, "unit"), "عشرة": (10, "teen"), "عشر": (10, "teen"), "عاشر": (10, "teen"),
    "عاشرة": (10, "teen"), "حداشر": (11, "teen"), "اتناشر": (12, "teen"),
    "تلاتاشر": (13, "teen"), "أربعتاشر": (14, "teen"), "خمستاشر": (15, "teen"),
    "ستاشر": (16, "teen"), "سبعتاشر": (17, "teen"), "تمنتاشر": (18, "teen"),
    "تسعتاشر": (19, "teen"), "عشرون": (20, "tens"), "عشرين": (20, "tens"),
    "ثلاثون": (30, "tens"), "ثلاثين": (30, "tens"), "تلاتين": (30, "tens"),
    "أربعون": (40, "tens"), "أربعين": (40, "tens"), "خمسون": (50, "tens"),
    "خمسين": (50, "tens"), "ستون": (60, "tens"), "ستين": (60, "tens"), "سبعون": (70, "tens"),
    "سبعين": (70, "tens"), "ثمانون": (80, "tens"), "ثمانين": (80, "tens"), "تسعون": (90, "tens"),
    "تسعين": (90, "tens"), "مائة": (100, "hundred"), "مئة": (100, "hundred"), "مية": (100, "hundred"),
    "مائتان": (200, "hundred"), "مائتين": (200, "hundred"), "ميتين": (200, "hundred"),
    "ثلاثمائة": (300, "hundred"), "أربعمائة": (400, "hundred"), "خمسمائة": (500, "hundred"),
    "ستمائة": (600, "hundred"), "سبعمائة": (700, "hundred"), "ثمانمائة": (800, "hundred"),
    "تسعمائة": (900, "hundred"), "ألف": (1000, "scale"), "الف": (1000, "scale"),
    "آلاف": (1000, "scale"),
}
_MENTION_TOKEN_RE = re.compile(
    r"\d+(?:[.,:/-]\d+)*(?:%|st|nd|rd|th)?|[^\W\d_]+(?:-[^\W\d_]+)*", re.IGNORECASE
)
def _ar_word_lookup(token: str) -> tuple[int, str] | None:
    candidates = [token]
    if token.startswith("ال") and len(token) > 2:
        candidates.append(token[2:])
    if token.startswith("و") and len(token) > 1:
        rest = token[1:]
        candidates.append(rest)
        if rest.startswith("ال") and len(rest) > 2:
            candidates.append(rest[2:])
    for candidate in candidates:
        found = _AR_NUMBER_WORDS.get(candidate)
        if found is not None:
            return found
    return None


def _ar_w_prefixed_lookup(token: str) -> tuple[int, str] | None:
    if token in _AR_NUMBER_WORDS or not token.startswith("و") or len(token) < 2:
        return None
    core = token[1:]
    if core.startswith("ال") and len(core) > 2:
        core = core[2:]
    return _AR_NUMBER_WORDS.get(core)


def _is_dual_number_token(token: str) -> bool:
    """Arabic dual ending (تين/تان) is a value-2 mention unless a word entry wins."""
    if _ar_word_lookup(token) is not None or len(token) < 5:
        return False
    if not token.endswith(("تين", "تان")):
        return False
    core = token
    for prefix in ("ال", "و", "ب"):
        if core.startswith(prefix) and len(core) > len(prefix):
            core = core[len(prefix) :]
            break
    return len(core) >= 5


def _parse_en_number(items: list[tuple[str, str]], index: int) -> tuple[int, int] | None:
    if items[index][0] != "word" or items[index][1].lower() not in _EN_NUMBER_WORDS:
        return None
    total = 0
    current = 0
    last_cat = ""
    position = index
    while position < len(items) and items[position][0] == "word":
        word = items[position][1].lower()
        if word == "and" and last_cat == "hundred" and position + 1 < len(items):
            following = items[position + 1]
            if following[0] == "word" and following[1].lower() in _EN_NUMBER_WORDS:
                position += 1
                continue
            break
        entry = _EN_NUMBER_WORDS.get(word)
        if entry is None:
            break
        value, category = entry
        if last_cat == "unit" and category not in ("hundred", "scale"):
            break
        if last_cat == "teen" and category not in ("hundred", "scale"):
            break
        if last_cat == "tens" and category not in ("unit", "scale"):
            break
        if last_cat == "scale" and category not in ("unit", "teen", "tens"):
            break
        if category in ("unit", "teen", "tens"):
            current += value
        elif category == "hundred":
            current = (current or 1) * 100
        else:
            total += (current or 1) * value
            current = 0
        last_cat = category
        position += 1
    if position == index:
        return None
    return total + current, position - index


def _parse_ar_number(items: list[tuple[str, str]], index: int) -> tuple[int, int] | None:
    if items[index][0] != "word":
        return None
    first = _ar_word_lookup(items[index][1])
    if first is None:
        return None
    value, category = first
    following = items[index + 1] if index + 1 < len(items) and items[index + 1][0] == "word" else None
    if category == "unit" and following is not None:
        if following[1] in ("عشر", "عشرة") and 1 <= value <= 9:
            return 10 + value, 2
        if following[1] in ("مائة", "مئة") and 1 <= value <= 9:
            return value * 100, 2
    if category == "teen":
        return value, 1
    total = value
    last_category = category
    consumed = 1
    position = index + 1
    while position < len(items) and items[position][0] == "word":
        entry = _ar_w_prefixed_lookup(items[position][1])
        if entry is None:
            break
        next_value, next_category = entry
        allowed = (last_category, next_category) in (
            ("hundred", "tens"),
            ("hundred", "unit"),
            ("unit", "tens"),
        )
        if next_category == "teen" or not allowed:
            break
        total += next_value
        last_category = next_category
        consumed += 1
        position += 1
    return total, consumed


def _digit_mention(token: str) -> tuple:
    text = token[:-1] if token.endswith("%") else token
    lowered = text.lower()
    for suffix in ("st", "nd", "rd", "th"):
        if lowered.endswith(suffix) and len(text) > 2 and text[-3].isdigit():
            text = text[:-2]
            break
    normalized = "".join(str(unicodedata.digit(char)) if char.isdigit() else char for char in text)
    parts = re.split(r"([.,:/-])", normalized)
    groups = parts[::2]
    separators = parts[1::2]
    if not separators:
        return ("raw", normalized) if len(normalized) >= 7 else ("num", int(normalized))
    if all(sep == "," for sep in separators) and len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:]):
        return ("num", int("".join(groups)))
    if len(separators) == 1 and separators[0] in ".,":
        return ("dec", (int(groups[0]), int(groups[1])))
    return ("parts", (tuple(separators), tuple(int(group) for group in groups)))


# Ambiguous number words (also ordinary nouns/pronouns) and every value-1
# word may cover a digit mention ONLY beside a number-context cue (unit
# word, neighbouring digit, or inside a compound) — otherwise a stray
# "second"/"one"/ثانية phantom-covers a dropped or invented digit.
_AMBIGUOUS_NUMBER_WORDS = frozenset({"second", "twice", "ثانية", "ثاني", "ست", "ألف"})
_UNIT_CUES = frozenset(
    {
        "minute", "minutes", "second", "seconds", "hour", "hours", "day", "days",
        "week", "weeks", "month", "months", "year", "years", "time", "times",
        "item", "items", "person", "people", "step", "steps", "word", "words",
        "meter", "meters", "kilometer", "kilometers", "percent",
        "دقيقة", "دقيقتان", "دقيقتين", "دقائق", "ثانية", "ثوان", "ثواني",
        "ساعة", "ساعات", "ساعتين", "مرة", "مرات", "يوم", "أيام", "ايام",
        "سنة", "سنوات", "شخص", "أشخاص", "خطوة", "خطوات", "كلمة", "كلمات",
        "متر", "أمتار", "كيلو", "كيلومتر",
    }
)


def _cue_forms(token: str) -> set[str]:
    forms = {token.lower(), token}
    core = token
    for prefix in ("ال", "و"):
        if core.startswith(prefix) and len(core) > len(prefix):
            core = core[len(prefix) :]
            forms.add(core)
            forms.add(core.lower())
            break
    return forms


def _has_number_context_cue(items: list[tuple[str, str]], index: int, consumed: int) -> bool:
    for neighbour in (index - 1, index + consumed):
        if neighbour < 0 or neighbour >= len(items):
            continue
        kind, token = items[neighbour]
        if kind == "digit":
            return True
        if _cue_forms(token) & _UNIT_CUES:
            return True
    return False


_ORDINAL_WORDS = frozenset({"first", "second", "أول", "أولى", "ثاني", "ثانية"})
_ORDINAL_STOPWORDS = frozenset(
    {
        "the", "a", "an", "of", "in", "on", "at", "to", "for", "with", "and", "or",
        "was", "is", "are", "be", "been", "has", "have", "had", "will", "would",
        "can", "could", "should", "may", "might", "do", "does", "did",
    }
)


def _is_content_word(items: list[tuple[str, str]], neighbour: int) -> bool:
    if neighbour < 0 or neighbour >= len(items):
        return False
    kind, token = items[neighbour]
    if kind != "word" or token.lower() in _ORDINAL_STOPWORDS:
        return False
    return _parse_en_number(items, neighbour) is None and _ar_word_lookup(token) is None


def _has_ordinal_cue(items: list[tuple[str, str]], index: int, token: str) -> bool:
    """Ordinal adjective position: English before its noun, Arabic after a
    definite noun (الطبعة الثانية). A time-noun ثانية after a verb is not."""
    forms = _cue_forms(token)
    if not (forms & _ORDINAL_WORDS):
        return False
    if forms & {"first", "second"}:
        return _is_content_word(items, index + 1)
    # Arabic ordinals: definite noun immediately before.
    return index > 0 and items[index - 1][0] == "word" and items[index - 1][1].startswith("ال")


def _word_mention_counts(
    token: str, value: int, consumed: int, items: list[tuple[str, str]], index: int
) -> bool:
    if consumed > 1:
        return True
    if value != 1 and not (_cue_forms(token) & _AMBIGUOUS_NUMBER_WORDS):
        return True
    return _has_number_context_cue(items, index, consumed) or _has_ordinal_cue(items, index, token)


def _numeric_mentions(text: str) -> list[tuple[tuple, bool]]:
    """Numeric mentions as ``(key, is_digit)`` pairs, in text order."""
    items: list[tuple[str, str]] = []
    for match in _MENTION_TOKEN_RE.finditer(text):
        token = match.group(0)
        if token[0].isdigit():
            items.append(("digit", token))
        else:
            items.extend(("word", part) for part in token.split("-"))
    mentions: list[tuple[tuple, bool]] = []
    index = 0
    while index < len(items):
        kind, token = items[index]
        if kind == "digit":
            mentions.append((_digit_mention(token), True))
            index += 1
            continue
        english = _parse_en_number(items, index)
        if english is not None:
            if _word_mention_counts(token, english[0], english[1], items, index):
                mentions.append((("num", english[0]), False))
            index += english[1]
            continue
        arabic = _parse_ar_number(items, index)
        if arabic is not None:
            if _word_mention_counts(token, arabic[0], arabic[1], items, index):
                mentions.append((("num", arabic[0]), False))
            index += arabic[1]
            continue
        if _is_dual_number_token(token):
            mentions.append((("dual", 2), False))
        index += 1
    return mentions


def _digits_match(source: str, answer: str) -> bool:
    """True when every digit mention is covered on the other side.

    A digit counts as covered by the same digit key or by a number word
    (Arabic duals count as the word 2); decimal/version/time/phone-shaped
    digit keys must recur as digits exactly. Word-only numbers are not
    policed: natural translation adds and drops pronoun uses of "one".
    """
    source_mentions = _numeric_mentions(source)
    answer_mentions = _numeric_mentions(answer)

    def pool(mentions: list[tuple[tuple, bool]]) -> Counter:
        counts: Counter = Counter()
        for key, _is_digit in mentions:
            if key[0] == "dual":
                counts[("num", 2)] += 1
            else:
                counts[key] += 1
        return counts

    def digit_counts(mentions: list[tuple[tuple, bool]]) -> Counter:
        return Counter(key for key, is_digit in mentions if is_digit)

    source_digits = digit_counts(source_mentions)
    answer_digits = digit_counts(answer_mentions)
    exact_source = Counter({k: c for k, c in source_digits.items() if k[0] != "num"})
    exact_answer = Counter({k: c for k, c in answer_digits.items() if k[0] != "num"})
    if exact_source != exact_answer:
        return False
    source_pool = pool(source_mentions)
    answer_pool = pool(answer_mentions)
    covered_by_answer = all(
        answer_pool[key] >= count for key, count in source_digits.items() if key[0] == "num"
    )
    covered_by_source = all(
        source_pool[key] >= count for key, count in answer_digits.items() if key[0] == "num"
    )
    return covered_by_answer and covered_by_source


def _marker_counts(text: str) -> Counter[str]:
    """Count protected markers, so each source marker must appear exactly once."""
    return Counter(_CHUNK_CONTEXT_MARKER_RE.findall(text))


class TranslationError(RuntimeError):
    """Raised when the translation runtime or model cannot be used."""


class TranslationRuntimeUnavailableError(TranslationError):
    """The runtime itself could not start (not a bad model answer).

    The stop path uses this to avoid a second 180 s startup attempt for the
    whole text after the tail already proved the runtime is down.
    """


class TranslationOutputTruncatedError(TranslationError):
    """The model stopped at ``max_tokens``; the answer is incomplete.

    llama.cpp signals this as ``finish_reason: "length"`` on
    ``/v1/chat/completions``. The partial text is never acceptable as a final
    translation: the caller must split the input and translate again.
    """

    def __init__(
        self,
        message: str,
        *,
        prompt_tokens: int,
        generated_tokens: int,
        token_source: str,
    ) -> None:
        super().__init__(message)
        self.prompt_tokens = prompt_tokens
        self.generated_tokens = generated_tokens
        self.token_source = token_source


@dataclass(frozen=True)
class _CompletionResult:
    text: str
    prompt_tokens: int
    generated_tokens: int
    token_source: str
    # The server's own split rates, when the build reports them. Kept apart
    # from our blended ``tok/s`` so a fast prompt pass cannot flatter the
    # generation speed.
    prompt_tok_s: float | None = None
    gen_tok_s: float | None = None


@dataclass
class _TranslationMetrics:
    groups: int = 0
    retries: int = 0
    requests: int = 0
    prompt_tokens: int = 0
    generated_tokens: int = 0
    request_ms: float = 0.0
    queue_wait_ms: float = 0.0
    configured_backend: str = "unknown"
    # Last server-reported split rates (None when the build omits ``timings``).
    prompt_tok_s: float | None = None
    gen_tok_s: float | None = None
    attempts_by_group: dict[str, int] = field(default_factory=dict)

    def next_attempt(self, group: str) -> int:
        attempt = self.attempts_by_group.get(group, 0) + 1
        self.attempts_by_group[group] = attempt
        return attempt


class TranslationCancelledError(RuntimeError):
    """Raised when an explicit caller cancel token fires; never a failure."""


# One user-facing notice per process while translation stays broken. The text
# is still delivered verbatim, so a repeating toast on every dictation would
# be noise. A later success clears the flag so a new failure is reported.
_translation_failed_notified = False
_translation_model_missing_notified = False
_translation_failed_lock = threading.Lock()
# Weak handle to the app, set by translate_text so service-level failures can
# reach the standalone tray without an app reference on the service itself.
_app_ref: Any = None


def _bind_app(app: Any | None) -> None:
    global _app_ref
    if app is None:
        return
    try:
        _app_ref = weakref.proxy(app)
    except TypeError:
        # Test doubles / non-weakrefable objects: the event still surfaces the
        # failure; only the standalone tray fallback is unavailable.
        _app_ref = app


def _publish_notice(message: str, app: Any | None) -> None:
    """Publish one localized notice through the shared catalogue event."""
    with contextlib.suppress(Exception):
        from voice_typer.server import event_bus

        event_bus.publish(
            {
                "type": "notification",
                "data": {
                    "title": APP_NAME,
                    "message": message,
                    "duration_ms": 0,
                    "critical": False,
                },
            }
        )
    if app is not None:
        with contextlib.suppress(Exception):
            from voice_typer.server.tray_types import is_tauri_sidecar

            if not is_tauri_sidecar():
                app.tray.notify(APP_NAME, message)


def notify_translation_failure(app: Any | None = None) -> None:
    """Surface one generic-failure notice per broken episode; never raise."""
    global _translation_failed_notified
    with _translation_failed_lock:
        if _translation_failed_notified:
            return
        _translation_failed_notified = True
    _publish_notice(i18n.t("notify.dictation_pipeline.translation_failed"), app)


def _notify_translation_model_missing(app: Any | None = None) -> None:
    """Missing GGUF: one actionable notice, never a raw error or a download."""
    global _translation_model_missing_notified
    with _translation_failed_lock:
        if _translation_model_missing_notified:
            return
        _translation_model_missing_notified = True
    _publish_notice(i18n.t("notify.dictation_pipeline.translation_model_missing"), app)


def _model_is_installed(config: Any) -> bool:
    """Use the same resolver the service uses, so tests patch one seam."""
    try:
        resolve_model_path(config)
        return True
    except TranslationError:
        return False


def note_use() -> None:
    """Record a successful POST with the shared model lifecycle."""
    from voice_typer.server.translation.lifecycle import note_use as shared_note_use

    shared_note_use()


def work_dir() -> Path:
    """Dedicated dir for the chat template, runtime log and bundled models."""
    return config_dir() / "translation"


def resolve_runtime_path(config: Any) -> Path:
    """Resolve the bundled llama-server (installer dirs; dev env escape hatch)."""
    path = translation_paths.resolve_runtime_path(config)
    if path is None:
        raise TranslationError(
            f"translation runtime not installed; bundle {translation_paths.RUNTIME_BASENAME} "
            f"with the app or set {translation_paths.RUNTIME_ENV}"
        )
    return path


def resolve_model_path(config: Any) -> Path:
    """Resolve the Q4 GGUF from the shared HF cache (never an Ollama blob)."""
    spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
    path = translation_paths.resolve_model_path(spec, config)
    if path is None:
        raise TranslationError(
            f"{spec.label} not installed; download {spec.repo_id} / {spec.filename} "
            f"into the HuggingFace hub cache or set {translation_paths.MODEL_ENV}"
        )
    return path


def _write_template(path: Path) -> None:
    """Write the embedded template with LF newlines, only when it changes."""
    try:
        if path.read_text(encoding="utf-8") == CHAT_TEMPLATE:
            return
    except OSError:
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    # Jinja accepts CRLF, but a stable LF file keeps the runtime log diffable.
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(CHAT_TEMPLATE)


class TranslationService:
    """Owns one llama-server subprocess and answers greedy translation calls."""

    def __init__(self, config: Any) -> None:
        self.config = config
        self.spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
        self._runtime_candidates = translation_paths.resolve_runtime_candidates(config)
        if not self._runtime_candidates:
            raise TranslationError(
                f"translation runtime not installed; bundle {translation_paths.RUNTIME_BASENAME} "
                f"in the runtime pack or set {translation_paths.RUNTIME_ENV}"
            )
        first = self._runtime_candidates[0]
        self.runtime_path = first.path
        self.runtime_variant = first.variant
        self.model_path = resolve_model_path(config)
        # GPU is automatic (no user setting): always request it; a CPU-only
        # build cannot serve -ngl 99, so the effective mode follows the
        # binary actually selected, never a requested setting (C-UI-15).
        self._gpu_requested = True
        self.gpu_enabled = self._gpu_requested and first.variant != "cpu"
        self.glossary = str(getattr(config, "translation_glossary", "") or "")
        self._runtime: RuntimeServer | None = None
        # _lock guards runtime creation/teardown only. Requests may overlap in
        # the server's four slots; _inflight makes stop() wait for them, and
        # _metrics_lock keeps the shared per-call counters atomic.
        self._lock = threading.RLock()
        self._inflight_cv = threading.Condition()
        self._inflight = 0
        self._stopping = False
        self._metrics_lock = threading.Lock()
        # Last measured generation rate, used by the speculative engine to
        # decide whether a started chunk can finish before stop.
        self.last_gen_tok_s: float | None = None
        # Dev 13g harness reads these after translate_chunk; production ignores
        # them. They stay on the service because the chunk call is the only
        # request boundary allowed to build context.
        self.last_chunk_prompt_tokens = 0
        self.last_chunk_generated_tokens = 0
        self.last_chunk_retries = 0

    def _spec(self) -> RuntimeSpec:
        root = work_dir()
        root.mkdir(parents=True, exist_ok=True)
        template_path = root / "index_translate_chat_template.jinja"
        _write_template(template_path)
        argv = [
            str(self.runtime_path),
            "-m",
            str(self.model_path),
            "--port",
            "{port}",
            "-c",
            str(_TOTAL_CTX),
            "--parallel",
            str(_SLOT_COUNT),
            "--kv-unified",
            "--kv-unified-per-slot",
            str(_CTX_PER_SLOT),
            "--jinja",
            "--chat-template-file",
            str(template_path),
            "--temp",
            "0",
            "-s",
            "0",
            "--reasoning",
            "off",
            "--alias",
            _ALIAS,
        ]
        if self.gpu_enabled:
            argv.extend(["-ngl", "99", "-fa", "on"])
        else:
            argv.extend(["-ngl", "0"])
        return RuntimeSpec(name="translation", argv=argv, log_path=root / "llama-server.log", log_tag="TRANSLATE")

    def _ensure_runtime(self) -> RuntimeServer:
        with self._lock:
            runtime = self._runtime
            if runtime is not None and runtime.running:
                return runtime
            last_exc: Exception | None = None
            for candidate in self._runtime_candidates:
                self.runtime_path = candidate.path
                self.runtime_variant = candidate.variant
                # A CPU build must never receive GPU-only flags.
                self.gpu_enabled = self._gpu_requested and candidate.variant != "cpu"
                try:
                    spec = self._spec()
                    runtime = RuntimeServer.start(spec, timeout_s=180.0)
                    log.info(
                        "[TRANSLATE] server startup: %s",
                        summarize_llama_startup_log(spec.log_path),
                    )
                    self._runtime = runtime
                    return runtime
                except Exception as exc:
                    last_exc = exc
                    log.warning(
                        "[TRANSLATE] runtime variant %s failed (%s); trying next installed variant",
                        candidate.variant,
                        exc,
                    )
            if last_exc is not None:
                raise last_exc
            raise TranslationError("no translation runtime variant could be started")

    def _record_request(
        self,
        prompt: str,
        prompt_tokens: int,
        generated_tokens: int,
        token_source: str,
        group: str,
        metrics: _TranslationMetrics,
        queue_wait_ms: float,
        request_ms: float,
        outcome: str,
        *,
        prompt_tok_s: float | None = None,
        gen_tok_s: float | None = None,
    ) -> None:
        with self._metrics_lock:
            metrics.requests += 1
            metrics.prompt_tokens += prompt_tokens
            if prompt_tok_s is not None:
                metrics.prompt_tok_s = prompt_tok_s
            if gen_tok_s is not None:
                metrics.gen_tok_s = gen_tok_s
                self.last_gen_tok_s = gen_tok_s
            metrics.generated_tokens += generated_tokens
            metrics.queue_wait_ms += queue_wait_ms
            metrics.request_ms += request_ms
            metrics.configured_backend = (
                self.runtime_variant if self.runtime_variant in {"cpu", "vulkan"} else "unknown"
            )
            attempt = metrics.next_attempt(group)
        token_rate = generated_tokens / (request_ms / 1000) if request_ms > 0 else 0.0
        # ``gpu_layers_cfg`` is deliberately short: the log redactor masks any
        # bare 20+ char ``word=`` key as a secret, so the longer name printed
        # as ``***=99`` and the field name disappeared from the line.
        log.debug(
            "[TRANSLATE] group=%s/%d attempt=%d queue_wait_ms=%.0f prompt_tokens=%d "
            "generated_tokens=%d request_ms=%.0f tok/s=%.1f configured_backend=%s gpu_layers_cfg=%s "
            "gen_tok_s=%s prompt_tok_s=%s token_source=%s outcome=%s",
            group,
            metrics.groups,
            attempt,
            queue_wait_ms,
            prompt_tokens,
            generated_tokens,
            request_ms,
            token_rate,
            metrics.configured_backend,
            "99" if self.gpu_enabled else "0",
            _fmt_rate(gen_tok_s),
            _fmt_rate(prompt_tok_s),
            token_source,
            outcome,
        )

    def _complete(
        self,
        prompt: str,
        *,
        cancel_event: threading.Event | None = None,
        metrics: _TranslationMetrics,
        group: str,
    ) -> str:
        queued_at = time.perf_counter()
        with self._inflight_cv:
            if self._stopping:
                raise TranslationRuntimeUnavailableError("translation runtime is stopping")
            self._inflight += 1
        try:
            queue_wait_ms = (time.perf_counter() - queued_at) * 1000
            request_started = time.perf_counter()
            try:
                if cancel_event is None:
                    raw_result = self._complete_locked(prompt)
                else:
                    raw_result = self._complete_locked(prompt, cancel_event=cancel_event)
            except TranslationCancelledError:
                raise
            except TranslationOutputTruncatedError as exc:
                request_ms = (time.perf_counter() - request_started) * 1000
                self._record_request(
                    prompt,
                    exc.prompt_tokens,
                    exc.generated_tokens,
                    exc.token_source,
                    group,
                    metrics,
                    queue_wait_ms,
                    request_ms,
                    "truncated",
                )
                raise
            except Exception:
                request_ms = (time.perf_counter() - request_started) * 1000
                self._record_request(
                    prompt,
                    estimate_tokens(prompt),
                    0,
                    "estimate",
                    group,
                    metrics,
                    queue_wait_ms,
                    request_ms,
                    "failed",
                )
                raise

            request_ms = (time.perf_counter() - request_started) * 1000
            if isinstance(raw_result, _CompletionResult):
                result = raw_result
            else:
                # Preserve compatibility with tests and integrations that
                # replace the locked request boundary with a string result.
                result = _CompletionResult(
                    str(raw_result), estimate_tokens(prompt), estimate_tokens(str(raw_result)), "estimate"
                )
            self._record_request(
                prompt,
                result.prompt_tokens,
                result.generated_tokens,
                result.token_source,
                group,
                metrics,
                queue_wait_ms,
                request_ms,
                "answered",
                prompt_tok_s=result.prompt_tok_s,
                gen_tok_s=result.gen_tok_s,
            )
            return result.text
        finally:
            with self._inflight_cv:
                self._inflight -= 1
                self._inflight_cv.notify_all()

    def _complete_locked(self, prompt: str, *, cancel_event: threading.Event | None = None) -> _CompletionResult | str:
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before request")
        try:
            runtime = self._ensure_runtime()
        except TranslationCancelledError:
            # A user cancel during the 180 s startup wait is NOT a runtime
            # failure. Propagate it unchanged so no failure notice is shown.
            raise
        except Exception as exc:
            # A dead runtime is NOT the same failure as a bad model answer:
            # the stop path must not spend another full startup budget on a
            # whole-text re-run (round 13c).
            raise TranslationRuntimeUnavailableError(f"translation runtime unavailable: {exc}") from exc
        payload = {
            "model": _ALIAS,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a translation engine. Output only the translation, never an explanation.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
            "seed": 0,
            "cache_prompt": False,
            "reasoning_effort": "none",
            "chat_template_kwargs": {"enable_thinking": False},
            "max_tokens": MAX_OUTPUT_TOKENS,
            "stream": False,
        }
        request = Request(
            f"{runtime.base_url}/v1/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=_REQUEST_TIMEOUT_S) as response:  # noqa: S310 - loopback
                body = json.loads(response.read().decode("utf-8"))
            if cancel_event is not None and cancel_event.is_set():
                raise TranslationCancelledError("translation cancelled while waiting for the model")
        except TimeoutError as exc:
            raise TranslationError(f"translation did not answer within {_REQUEST_TIMEOUT_S:.0f}s") from exc
        except HTTPError as exc:
            raise TranslationError(f"translation service returned HTTP {exc.code}") from exc
        except (URLError, OSError, ValueError) as exc:
            raise TranslationError(f"translation request failed: {exc}") from exc
        try:
            choice = body["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise TranslationError("translation response had no message content") from exc
        if not isinstance(content, str):
            raise TranslationError("translation response content was not text")
        finish_reason = choice.get("finish_reason")
        usage = body.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        generated_tokens = None
        if isinstance(usage, dict):
            generated_tokens = usage.get("completion_tokens", usage.get("output_tokens"))
        # llama.cpp reports its own split of prompt vs generation speed in
        # ``timings``. Reading it keeps the generation rate honest: our blended
        # ``tok/s`` divides by total request time, which includes the prompt.
        timings = body.get("timings")
        prompt_tok_s = _nonnegative_rate(timings.get("prompt_per_second")) if isinstance(timings, dict) else None
        gen_tok_s = _nonnegative_rate(timings.get("predicted_per_second")) if isinstance(timings, dict) else None
        http_prompt_tokens = _nonnegative_token_count(prompt_tokens)
        http_generated_tokens = _nonnegative_token_count(generated_tokens)
        prompt_from_http = http_prompt_tokens is not None
        generated_from_http = http_generated_tokens is not None
        resolved_prompt_tokens = http_prompt_tokens if http_prompt_tokens is not None else estimate_tokens(prompt)
        resolved_generated_tokens = (
            http_generated_tokens if http_generated_tokens is not None else estimate_tokens(content)
        )
        if prompt_from_http and generated_from_http:
            token_source = "http"
        elif prompt_from_http or generated_from_http:
            token_source = "mixed"
        else:
            token_source = "estimate"
        # finish_reason is authoritative. The usage fallback covers older
        # llama.cpp builds that omit it; a complete answer that happens to use
        # exactly max_tokens is NOT treated as truncated.
        truncated = finish_reason == "length" or (finish_reason is None and http_generated_tokens == MAX_OUTPUT_TOKENS)
        if truncated:
            raise TranslationOutputTruncatedError(
                f"translation output hit the {MAX_OUTPUT_TOKENS}-token cap (finish_reason={finish_reason!r})",
                prompt_tokens=resolved_prompt_tokens,
                generated_tokens=(http_generated_tokens if http_generated_tokens is not None else MAX_OUTPUT_TOKENS),
                token_source=token_source,
            )
        note_use()
        return _CompletionResult(
            content.strip(),
            resolved_prompt_tokens,
            resolved_generated_tokens,
            token_source,
            prompt_tok_s=prompt_tok_s,
            gen_tok_s=gen_tok_s,
        )

    def ensure_runtime(self) -> None:
        """Start (or reuse) the single model process without translating."""
        self._ensure_runtime()

    def runtime_running(self) -> bool:
        """Whether this service still owns a live llama-server process."""
        runtime = self._runtime
        return runtime is not None and runtime.running

    def is_busy(self) -> bool:
        """Whether a POST or runtime start currently holds the request lock."""
        if not self._lock.acquire(blocking=False):
            return True
        self._lock.release()
        return False

    def _retry_smaller(
        self,
        group: str,
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
        depth: int,
        reason: str,
        metrics: _TranslationMetrics,
        group_label: str,
        context: tuple[str, str] | None = None,
        validate: Callable[[str, Counter[str]], None] | None = None,
    ) -> str:
        """Split a rejected group at sentence boundaries and translate again."""
        if depth >= _MAX_TRUNCATION_RETRIES:
            raise TranslationError(f"{reason} after {depth} retries (input budget {max_tokens} tokens)")
        metrics.retries += 1
        next_budget = max(_MIN_RETRY_INPUT_TOKENS, max_tokens // 2)
        sub_groups = group_chunks(group, next_budget)
        # A deterministic (temperature 0) model answers an identical prompt
        # identically, so resending the same group at a smaller nominal
        # budget is pure waste (2026-12-08 log: three identical 643/448-token
        # requests). Halve locally until the split actually changes the
        # input; if it never can, fail now instead of paying for echoes.
        while len(sub_groups) == 1 and sub_groups[0] == group and next_budget > 32:
            reduced = max(32, next_budget // 2)
            if reduced >= next_budget:
                break
            next_budget = reduced
            sub_groups = group_chunks(group, next_budget)
        if len(sub_groups) == 1 and sub_groups[0] == group:
            raise TranslationError(
                f"{reason} after {depth + 1} retries (input budget {next_budget} tokens, unsplittable group)"
            )
        log.warning(
            "[TRANSLATE] %s for %d chars; splitting into %d groups (retry %d/%d, input budget %d tokens)",
            reason,
            len(group),
            len(sub_groups),
            depth + 1,
            _MAX_TRUNCATION_RETRIES,
            next_budget,
        )
        results = [
            self._translate_group(
                sub,
                spans,
                target,
                cancel_event,
                next_budget,
                depth + 1,
                metrics,
                f"{group_label}.{index + 1}",
                context,
                validate,
            )
            for index, sub in enumerate(sub_groups)
        ]
        return join_translations(sub_groups, results)

    def _translate_group(
        self,
        group: str,
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
        depth: int = 0,
        metrics: _TranslationMetrics | None = None,
        group_label: str = "1",
        context: tuple[str, str] | None = None,
        validate: Callable[[str, Counter[str]], None] | None = None,
    ) -> str:
        """Translate one group; retry with smaller groups on a bad model answer.

        Group chunking bounds the INPUT. Two model failures are handled here:
        ``finish_reason == "length"`` (truncated answer) and a degenerate
        answer that echoes the marker-preservation instruction instead of
        translating. Neither is ever delivered as a final dictation.
        """
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before group")
        metrics = metrics or _TranslationMetrics()
        group_spans = [(marker, original) for marker, original in spans if marker in group]
        prompt = build_user_prompt(group, target, self.glossary, tuple(marker for marker, _ in group_spans))
        if context is not None:
            prompt = _build_chunk_context_block(*context) + prompt
        try:
            translated = self._complete(
                prompt,
                cancel_event=cancel_event,
                metrics=metrics,
                group=group_label,
            )
        except TranslationRuntimeUnavailableError:
            # A dead process cannot be fixed by making the prompt smaller.
            # Never enter the truncation/group-splitting retry loop: that
            # would pay another 180 s startup wait per group (round 13d).
            raise
        except TranslationOutputTruncatedError:
            return self._retry_smaller(
                group,
                spans,
                target,
                cancel_event,
                max_tokens,
                depth,
                "output cap hit",
                metrics,
                group_label,
                context,
                validate,
            )
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled after a group answered")
        if not translated:
            raise TranslationError("translation chunk response was empty")
        kind = _implausibility_kind(translated)
        if kind is not None:
            return self._retry_smaller(
                group,
                spans,
                target,
                cancel_event,
                max_tokens,
                depth,
                f"implausible model output kind={kind}",
                metrics,
                group_label,
                context,
                validate,
            )
        if context is not None and _chunk_context_echoed(translated, *context):
            return self._retry_smaller(
                group,
                spans,
                target,
                cancel_event,
                max_tokens,
                depth,
                "context echo",
                metrics,
                group_label,
                context,
                validate,
            )
        if validate is not None:
            # Per-group expectation: a split subgroup's prompt lists only its
            # own markers, so its answer can only be judged against those.
            # Judging it against the whole chunk's markers failed every
            # correctly-split retry (2026-12-08 protected-span trace).
            validate(translated, Counter(marker for marker, _ in group_spans))
        return restore_spans(translated, group_spans)

    def _translate_groups(
        self,
        groups: list[str],
        spans: list[tuple[str, str]],
        target: str,
        cancel_event: threading.Event | None,
        max_tokens: int,
        metrics: _TranslationMetrics,
    ) -> str:
        """Translate over-long groups in parallel through the shared slots."""
        if len(groups) > 1:
            # One startup attempt pays for all parallel groups. Without this,
            # four threads could each discover a dead runtime and log four
            # failures (round 13d's single-wait guarantee).
            if cancel_event is not None and cancel_event.is_set():
                raise TranslationCancelledError("translation cancelled before groups")
            try:
                self._ensure_runtime()
            except TranslationCancelledError:
                raise
            except Exception as exc:
                raise TranslationRuntimeUnavailableError(f"translation runtime unavailable: {exc}") from exc
        if len(groups) == 1:
            return self._translate_group(
                groups[0], spans, target, cancel_event, max_tokens, metrics=metrics, group_label="1"
            )
        with ThreadPoolExecutor(max_workers=min(_SLOT_COUNT, len(groups)), thread_name_prefix="TranslateGroup") as pool:
            futures = [
                pool.submit(
                    lambda group=group, index=index: self._translate_group(
                        group,
                        spans,
                        target,
                        cancel_event,
                        max_tokens,
                        metrics=metrics,
                        group_label=str(index + 1),
                    )
                )
                for index, group in enumerate(groups)
            ]
            results = [future.result() for future in futures]
        return join_translations(groups, results)

    def _log_translation_summary(
        self,
        input_chars: int,
        output_chars: int,
        metrics: _TranslationMetrics,
        started_at: float,
        outcome: str,
    ) -> None:
        total_ms = (time.perf_counter() - started_at) * 1000
        total_seconds = total_ms / 1000
        token_rate = metrics.generated_tokens / total_seconds if total_seconds > 0 else 0.0
        log.info(
            "[TRANSLATE] done: in=%d out=%d chars, groups=%d retries=%d total=%.1fs "
            "configured_backend=%s gpu_layers_cfg=%s gen_tok_s=%s prompt_tok_s=%s "
            "prompt_tokens=%d generated_tokens=%d tok/s=%.1f outcome=%s",
            input_chars,
            output_chars,
            metrics.groups,
            metrics.retries,
            total_seconds,
            metrics.configured_backend,
            "99" if self.gpu_enabled else "0",
            _fmt_rate(metrics.gen_tok_s),
            _fmt_rate(metrics.prompt_tok_s),
            metrics.prompt_tokens,
            metrics.generated_tokens,
            token_rate,
            outcome,
        )

    def translate(
        self,
        text: str,
        target_code: str,
        *,
        cancel_event: threading.Event | None = None,
    ) -> str:
        """Translate one Stage A text; returns the source unchanged on error.

        Text under the output-aware estimate takes one call. Longer text is
        grouped at sentence boundaries before POST; a failure in any group
        keeps the whole original text and raises one notice. Cancellation is
        not a failure.
        """
        return self.translate_with_outcome(text, target_code, cancel_event=cancel_event)[0]

    def translate_with_outcome(
        self,
        text: str,
        target_code: str,
        *,
        cancel_event: threading.Event | None = None,
        notify: bool = True,
    ) -> tuple[str, str]:
        """Translate, returning ``(text, outcome)``.

        ``outcome`` is ``"translated"`` for a successful request (even when
        the model legitimately echoes the source), ``"unchanged"`` when no
        request was needed, ``"fallback"`` for a model failure, and
        ``"runtime_down"`` when the runtime itself could not start. Callers
        that must tell a real failure from a legitimately identical
        translation read the outcome, never text equality (round 13b).
        ``notify=False`` lets a speculative tail call stay silent while the
        whole-text path owns the single user-visible notice (round 13c).
        """
        global _translation_failed_notified
        if cancel_event is not None and cancel_event.is_set():
            raise TranslationCancelledError("translation cancelled before start")
        target = normalize_language_code(target_code)
        if not target or not text.strip():
            return text, "unchanged"
        started_at = time.perf_counter()
        metrics = _TranslationMetrics()
        protected, spans = protect_spans(text)
        budget = SAFE_INPUT_TOKENS
        try:
            output_budget = output_input_token_budget(protected, target)
            groups = sentence_chunks_for_output_budget(protected, output_budget)
            bounded_groups: list[str] = []
            for group in groups:
                if estimate_tokens(group) > budget:
                    bounded_groups.extend(group_chunks(group, budget))
                else:
                    bounded_groups.append(group)
            metrics.groups = len(bounded_groups)
            if len(bounded_groups) == 1:
                result = self._translate_group(bounded_groups[0], spans, target, cancel_event, budget, metrics=metrics)
            else:
                result = self._translate_groups(bounded_groups, spans, target, cancel_event, budget, metrics)
        except TranslationCancelledError:
            raise
        except TranslationRuntimeUnavailableError as exc:
            log.warning("[TRANSLATE] %s; keeping original text", exc)
            if notify:
                notify_translation_failure(_app_ref)
            self._log_translation_summary(len(text), len(text), metrics, started_at, "fallback")
            return text, "runtime_down"
        except TranslationError as exc:
            log.warning("[TRANSLATE] %s; keeping original text", exc)
            if notify:
                notify_translation_failure(_app_ref)
            self._log_translation_summary(len(text), len(text), metrics, started_at, "fallback")
            return text, "fallback"
        except Exception:
            log.exception("[TRANSLATE] unexpected failure; keeping original text")
            if notify:
                notify_translation_failure(_app_ref)
            self._log_translation_summary(len(text), len(text), metrics, started_at, "fallback")
            return text, "fallback"
        with _translation_failed_lock:
            _translation_failed_notified = False
            _translation_model_missing_notified = False
        self._log_translation_summary(len(text), len(result), metrics, started_at, "translated")
        return result, "translated"

    def translate_chunk(
        self,
        text: str,
        target_code: str,
        *,
        cancel_event: threading.Event | None = None,
        context_source: str = "",
        context_translation: str = "",
        max_input_tokens: int = SAFE_INPUT_TOKENS,
    ) -> str:
        """Translate ONE speculative chunk for the incremental engine.

        This is the single call site the incremental feature builds its
        request on. ``context_source`` / ``context_translation`` are dev-only
        13g seams; the context block is built here, never in the engine or the
        harness. The cap and marker stripping live in the same request layer.

        Deliberately different from :meth:`translate`: no per-call summary
        line (the engine reports once per dictation), no failure notice (the
        stop path owns the user-visible notice), and any error propagates so
        the engine can abandon speculation. Retries and the plausibility gate
        are the same code path. A chunk answer must return every protected
        marker exactly once and preserve every numeric mention; otherwise the
        engine refuses to cache it and translates that region normally.
        """
        target = normalize_language_code(target_code)
        if not target or not text.strip():
            return text
        protected, spans = protect_spans(text)

        def _validate(raw_answer: str, group_markers: Counter[str]) -> None:
            # ``group_markers`` is this (sub)group's own marker set; the
            # whole-chunk set is only the expectation at depth 0. Comparing
            # a split subgroup against the whole chunk rejected answers
            # that preserved every marker they were actually given.
            if _marker_counts(raw_answer) != group_markers:
                raise TranslationError("protected span guard failed")

        metrics = _TranslationMetrics()
        metrics.groups = 1
        context = (context_source, context_translation) if context_source or context_translation else None
        max_tokens = max(1, min(max_input_tokens, SAFE_INPUT_TOKENS))
        try:
            answer = self._translate_group(
                protected,
                spans,
                target,
                cancel_event,
                max_tokens,
                metrics=metrics,
                context=context,
                validate=_validate,
            )
        finally:
            # A failed chunk still owns its counts: the dev harness must be
            # able to attribute an echo/guard failure to the request that
            # caused it, not to the next successful call.
            with self._metrics_lock:
                self.last_chunk_prompt_tokens = metrics.prompt_tokens
                self.last_chunk_generated_tokens = metrics.generated_tokens
                self.last_chunk_retries = metrics.retries
        if not _digits_match(text, answer):
            raise TranslationError("digit guard failed")
        return answer

    def stop(self) -> None:
        """Stop the owned runtime; safe to call twice.

        Waits for any in-flight request: terminating the process mid-POST would
        turn a healthy translation into a spurious failure.
        """
        # Let a POST finish before killing the process it is talking to, and
        # refuse any NEW request for the whole stop window. Without the flag,
        # a request could start between the wait and the kill.
        with self._inflight_cv:
            self._stopping = True
            try:
                while self._inflight:
                    self._inflight_cv.wait(timeout=1.0)
                with self._lock:
                    runtime = self._runtime
                    if runtime is not None:
                        runtime.stop()
                        self._runtime = None
            finally:
                self._stopping = False
                self._inflight_cv.notify_all()


_SERVICE: TranslationService | None = None
_SERVICE_KEY: tuple[object, ...] | None = None
_SERVICE_LOCK = threading.Lock()


def _service_key(config: Any) -> tuple[object, ...]:
    """Settings that change the runtime identity (GPU is automatic)."""
    return (
        str(getattr(config, "translation_model", "") or ""),
        str(getattr(config, "translation_model_path", "") or ""),
        str(getattr(config, "translation_runtime_path", "") or ""),
        True,
        str(getattr(config, "translation_glossary", "") or ""),
    )


def get_service(config: Any) -> TranslationService:
    """Return the cached service, replacing it when translation settings change."""
    global _SERVICE, _SERVICE_KEY
    key = _service_key(config)
    with _SERVICE_LOCK:
        if _SERVICE is None or key != _SERVICE_KEY:
            if _SERVICE is not None:
                _SERVICE.stop()
            _SERVICE = TranslationService(config)
            _SERVICE_KEY = key
        return _SERVICE


def is_loaded(config: Any) -> bool:
    """True only when the cached runtime is live for THESE exact settings."""
    with _SERVICE_LOCK:
        return _SERVICE is not None and _service_key(config) == _SERVICE_KEY and _SERVICE.runtime_running()


def service_is_busy() -> bool:
    """True while a POST or runtime start holds the service request lock."""
    with _SERVICE_LOCK:
        service = _SERVICE
    return service is not None and service.is_busy()


def stop_cached_service() -> None:
    """Unload the runtime, keeping the service and its settings key intact."""
    with _SERVICE_LOCK:
        if _SERVICE is not None:
            _SERVICE.stop()


def prewarm(config: Any) -> bool:
    """Explicit best-effort load via the shared lifecycle; never downloads."""
    from voice_typer.server import model_lifecycle
    from voice_typer.server.translation import lifecycle

    if not bool(getattr(config, "translation_enabled", False)) or not _model_is_installed(config):
        return False
    lifecycle.register()
    policy = model_lifecycle.get(lifecycle.KIND)
    if policy is None:
        return False
    try:
        return bool(policy.is_loaded(config) or policy.load(config))
    except Exception:
        log.warning("[TRANSLATE] explicit load failed; Stage B stays lazy", exc_info=True)
        return False


def translate_text_outcome(
    text: str,
    config: Any,
    target_code: str,
    spoken_code: str = "",
    app: Any | None = None,
    *,
    cancel_event: threading.Event | None = None,
    notify: bool = True,
    service: Any | None = None,
) -> tuple[str, str]:
    """Stage B entry with an EXPLICIT success/failure signal.

    Returns ``(result, outcome)``: ``"translated"``, ``"unchanged"``,
    ``"fallback"`` or ``"runtime_down"``. ``notify=False`` suppresses the
    user-visible notice so a speculative tail cannot toast before the
    authoritative whole-text path has decided (round 13c). Text equality is
    never a failure signal (round 13b).
    """
    _bind_app(app)
    if cancel_event is not None and cancel_event.is_set():
        raise TranslationCancelledError("translation cancelled before start")
    target = normalize_language_code(target_code)
    spoken = normalize_language_code(spoken_code or str(getattr(config, "language", "") or ""))
    if not bool(getattr(config, "translation_enabled", False)):
        return text, "unchanged"
    if target and target not in TRANSLATION_TARGETS:
        log.warning("[TRANSLATE] unsupported target %r; keeping original text", target)
        if notify:
            notify_translation_failure(app)
        return text, "fallback"
    if not needs_translation(text, target, spoken):
        return text, "unchanged"
    spec = resolve_spec(str(getattr(config, "translation_model", "") or ""))
    if not _model_is_installed(config):
        # Fast refusal: no service construction, no process start, no download.
        # The original text is always kept and the user gets one actionable
        # notice instead of a raw TranslationError. No notice when Stage B
        # would have been skipped anyway (same language / empty text).
        log.warning("[TRANSLATE] %s not installed; keeping original text", spec.label)
        if notify:
            _notify_translation_model_missing(app)
        return text, "fallback"
    try:
        # A caller that captured one service (incremental tail + whole-text
        # rerun) keeps using it, so a settings switch between the two calls
        # cannot splice two translators into one dictation.
        svc_obj = service if service is not None else get_service(config)
        return svc_obj.translate_with_outcome(text, target, cancel_event=cancel_event, notify=notify)
    except TranslationCancelledError:
        raise
    except TranslationRuntimeUnavailableError as exc:
        log.warning("[TRANSLATE] %s; keeping original text", exc)
        if notify:
            notify_translation_failure(app)
        return text, "runtime_down"
    except TranslationError as exc:
        log.warning("[TRANSLATE] %s; keeping original text", exc)
        if notify:
            notify_translation_failure(app)
        return text, "fallback"
    except Exception:
        log.exception("[TRANSLATE] unexpected failure; keeping original text")
        if notify:
            notify_translation_failure(app)
        return text, "fallback"


def translate_text(
    text: str,
    config: Any,
    target_code: str,
    spoken_code: str = "",
    app: Any | None = None,
    *,
    cancel_event: threading.Event | None = None,
    service: Any | None = None,
) -> str:
    """Entry point used by the dictation pipeline's TranslationStage.

    ``app`` is optional and only used to surface a standalone-mode failure
    toast; the translation decision itself never depends on it.
    """
    return translate_text_outcome(
        text,
        config,
        target_code,
        spoken_code,
        app,
        cancel_event=cancel_event,
        service=service,
    )[0]


def shutdown() -> None:
    """Stop the cached runtime at process exit."""
    global _SERVICE, _SERVICE_KEY, _translation_failed_notified, _translation_model_missing_notified
    with _SERVICE_LOCK:
        if _SERVICE is not None:
            _SERVICE.stop()
        _SERVICE = None
        _SERVICE_KEY = None
    with _translation_failed_lock:
        _translation_failed_notified = False
        _translation_model_missing_notified = False


atexit.register(shutdown)
