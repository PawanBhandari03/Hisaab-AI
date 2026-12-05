from __future__ import annotations

import re
import unicodedata

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")

MARATHI_MARKERS = ("आहे", "मी ", "माझ", "कधी", "मिळणार", "बोलतोय", "बोलते", "णार", "आम्ही", "तुम्ही", "नाही", "होते",
                   "पाठवला", "गोणी", "कांदा", "कांद्या", "शेठ", "करा", "झाले", "काय", "दिला")
HINDI_MARKERS = ("है", "मैं", "मेरा", "मेरे", "कब", "हूँ", "हूं", "नहीं", "था", "रहा", "बोरी", "प्याज", "मिलेगा",
                 "आपका", "आप ", "क्या", "दिया", "भेजा")
HINGLISH_MARKERS = ("hai", "kab", "kal", "mera", "mere", "paisa", "paise", "bhai", "bhau", "wala", "diya", "tha",
                    "milega", "kya", "nahi", "bori", "katta", "pyaaz", "kanda", "aa raha", "hoon", "seth", "ji ")


def normalize_digits(text: str) -> str:
    return unicodedata.normalize("NFC", text).translate(DEVANAGARI_DIGITS)


def detect_language(text: str) -> str:
    """mr, hi, hinglish or en, from the script and common words."""
    text = normalize_digits(text)
    if DEVANAGARI.search(text):
        mr = sum(text.count(m) for m in MARATHI_MARKERS)
        hi = sum(text.count(m) for m in HINDI_MARKERS)
        return "mr" if mr > hi else "hi"
    low = f" {text.casefold()} "
    return "hinglish" if sum(m in low for m in HINGLISH_MARKERS) >= 2 else "en"


LANGUAGE_NAMES = {"mr": "Marathi", "hi": "Hindi", "hinglish": "Hinglish", "en": "English"}


def numbers_in(text: str) -> list[str]:
    """Every number in the text, digits only (commas and Devanagari digits normalised)."""
    text = normalize_digits(text)
    return [n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def squash(text: str) -> str:
    return re.sub(r"[^\wऀ-ॿ]+", " ", normalize_digits(text)).casefold().strip()


def inr(amount: float | int) -> str:
    """Indian digit grouping: 172845 -> 1,72,845."""
    value = int(round(amount))
    sign, s = ("-" if value < 0 else ""), str(abs(value))
    if len(s) <= 3:
        return sign + s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return sign + ",".join(groups + [tail])


# Spellings that sound the same: speech-to-text writes शीरु for शिरूर and इर्फान for इरफान; people type Shiroor.
SOUND_ALIKE = (("्", ""), ("ी", "ि"), ("ू", "ु"), ("़", ""), ("ँ", "ं"), ("ee", "i"), ("oo", "u"), ("aa", "a"),
               ("w", "v"))


def sound(text: str) -> str:
    """squash(), then ignore long/short vowels, nukta and half-letters."""
    out = squash(text)
    for a, b in SOUND_ALIKE:
        out = out.replace(a, b)
    return out
