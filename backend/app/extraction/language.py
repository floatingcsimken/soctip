"""Is the incident text Hungarian or English? It decides the extraction path.

Hungarian text is translated by the model in the decomposition step, as before. English
text skips the translation: the model would only copy the text, which is about half of
that step's output (docs/adr/0006). A wrong "Hungarian" costs time only, a wrong
"English" would search with untranslated Hungarian sentences, so in doubt (mixed text): Hungarian.

A small rule, not a language identification library: the two languages are told apart
by Hungarian accented letters and frequent Hungarian words, and the rule is easy to
check. English logs with a Hungarian name ("Kovács Ádám") stay English. Hungarian
written without accents is caught only by its frequent words.

The frontend has the same rule (frontend/src/language.ts) for the warning while
typing; the shared cases in the tests keep the two in line.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

Language = Literal["hu", "en"]

HUNGARIAN_LETTERS = frozenset("áéíóöőúüű")
# Frequent Hungarian words that are no English words ("a", "is", "van" are both)
HUNGARIAN_WORDS = frozenset(
    {
        "és", "es", "hogy", "egy", "az", "nem", "volt", "lett", "után", "utan", "majd",
        "vagy", "meg", "amely", "amelyet", "ami", "amit", "ezután", "ezutan", "során",
        "soran", "keresztül", "segítségével", "miatt", "alatt", "szerint", "pedig",
        "csak", "már", "még", "több", "egyik", "gépen", "gepen", "gépről", "géppel",
        "felhasználó", "felhasznalo", "fiók", "fiokkal", "fájlt", "fajlt", "parancsot",
        "támadó", "tamado", "szerverre", "szerverről", "hálózaton", "jelszó", "jelszavat",
    }
)
WORD = re.compile(r"[^\W\d_]+")

ACCENTED_SHARE = 0.15  # of the words: typical Hungarian prose is far above, logs far below
WORD_HITS, WORD_SHARE = 2, 0.03


def detect_language(text: str) -> Language:
    # "á" may arrive as "a" plus a combining accent (NFD, e.g. copied on macOS): compose it
    words = WORD.findall(unicodedata.normalize("NFC", text).lower())
    if not words:
        return "en"
    accented = sum(1 for w in words if any(c in HUNGARIAN_LETTERS for c in w))
    hits = sum(1 for w in words if w in HUNGARIAN_WORDS)
    if accented / len(words) >= ACCENTED_SHARE:
        return "hu"
    if hits >= WORD_HITS and hits / len(words) >= WORD_SHARE:
        return "hu"
    return "en"
