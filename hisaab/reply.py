"""Replies in the farmer's language: English draft → SIE translation → number/crop check → guard.

Translation models mangle crop names and units (madlad turned कांदा/onion into garlic and goni/bags into kg in
testing), so a translation is only used if every number and the right crop word survive; otherwise the next
model is tried, and the last resort is a hand-written template in that language.
"""

from __future__ import annotations

import re
from typing import Any

from . import sie
from .config import model
from .textutil import LANGUAGE_NAMES, inr, normalize_digits, numbers_in

LANG_TAG = {"hi": "hi", "mr": "mr"}


def _fmt_kg(kg: float) -> str:
    return inr(kg)


TEMPLATES: dict[str, dict[str, str]] = {
    "payout_ready": {
        "en": ("Namaste {name} ji. Your {crop_en} lot {lot} ({bags} bags, {kg} kg) was sold at Rs {rate} per quintal. "
               "After commission and charges, your payout is Rs {net}.{advance_en} "
               "The money will be sent once the agent approves it."),
        "hi": ("नमस्ते {name_local} जी। आपका {crop_hi} लॉट {lot} ({bags} बोरी, {kg} किलो) ₹{rate} प्रति क्विंटल पर बिका। "
               "कमीशन और खर्च काटकर आपका भुगतान ₹{net} है।{advance_hi} आढ़तिया की मंज़ूरी के बाद पैसे भेज दिए जाएँगे।"),
        "mr": ("नमस्कार {name_local}. तुमचा {crop_mr} लॉट {lot} ({bags} गोणी, {kg} किलो) ₹{rate} प्रति क्विंटल दराने विकला गेला. "
               "कमिशन व खर्च वजा करून तुमचे देय ₹{net} आहे.{advance_mr} आडत्याच्या मंजुरीनंतर पैसे पाठवले जातील."),
    },
    "ask_identity": {
        "en": "Namaste. We have more than one {name} from {village} in our books. Please tell us your father's name: {options_en}?",
        "hi": "नमस्ते। हमारे खाते में {village_local} के एक से ज़्यादा {name_local} हैं। कृपया अपने पिता का नाम बताइए: {options_local}?",
        "mr": "नमस्कार. आमच्या खात्यात {village_local} येथील एकापेक्षा जास्त {name_local} आहेत. कृपया तुमच्या वडिलांचे नाव सांगा: {options_local}?",
    },
    "weight_recorded": {
        "en": "Namaste {name} ji. Your {crop_en} lot {lot} was weighed: {bags} bags, net {kg} kg. We will tell you the rate once it is sold.",
        "hi": "नमस्ते {name_local} जी। आपका {crop_hi} लॉट {lot} तौला गया: {bags} बोरी, शुद्ध वज़न {kg} किलो। बिकने पर हम आपको भाव बताएँगे।",
        "mr": "नमस्कार {name_local}. तुमच्या {crop_mr} लॉट {lot} चे वजन झाले: {bags} गोणी, निव्वळ वजन {kg} किलो. विक्री झाल्यावर आम्ही तुम्हाला भाव कळवू.",
    },
    "arrival_registered": {
        "en": "Namaste {name} ji. We have noted your {bags} bags of {crop_en}. Lot number {lot} is reserved for you. Please bring the weighbridge slip when you unload.",
        "hi": "नमस्ते {name_local} जी। आपकी {bags} बोरी {crop_hi} दर्ज कर ली गई है। आपके लिए लॉट नंबर {lot} रखा गया है। माल उतारते समय काँटे की पर्ची साथ लाइए।",
        "mr": "नमस्कार {name_local}. तुमच्या {bags} गोणी {crop_mr} ची नोंद झाली आहे. तुमच्यासाठी लॉट क्रमांक {lot} राखून ठेवला आहे. माल उतरवताना काट्याची पावती आणा.",
    },
    "lot_status": {
        "en": ("Namaste {name} ji. Your {crop_en} lot {lot} ({bags} bags) is not sold yet. Today's {crop_en} rate in nearby "
               "markets is Rs {low} to Rs {high} per quintal, median Rs {median}. We will try to get you the best rate."),
        "hi": ("नमस्ते {name_local} जी। आपका {crop_hi} लॉट {lot} ({bags} बोरी) अभी बिका नहीं है। आज आसपास की मंडियों में {crop_hi} का भाव "
               "₹{low} से ₹{high} प्रति क्विंटल है, औसत ₹{median}। हम आपको सबसे अच्छा भाव दिलाने की कोशिश करेंगे।"),
        "mr": ("नमस्कार {name_local}. तुमचा {crop_mr} लॉट {lot} ({bags} गोणी) अजून विकला गेलेला नाही. आज जवळच्या बाजारांतील "
               "{crop_mr} भाव: ₹{low} ते ₹{high} प्रति क्विंटल, सरासरी ₹{median}. तुम्हाला सर्वोत्तम भाव मिळवून देण्याचा प्रयत्न करू."),
    },
    "not_found": {
        "en": "Namaste. We could not find you in our books. Please send your full name, your father's name and your village.",
        "hi": "नमस्ते। हमें आपका नाम हमारे खाते में नहीं मिला। कृपया अपना पूरा नाम, पिता का नाम और गाँव भेजिए।",
        "mr": "नमस्कार. आमच्या खात्यात तुमचे नाव सापडले नाही. कृपया तुमचे पूर्ण नाव, वडिलांचे नाव आणि गाव पाठवा.",
    },
}

ADVANCE = {
    "en": " Rs {advance} was adjusted against your advance.",
    "hi": " आपकी पेशगी में से ₹{advance} काटे गए।",
    "mr": " तुमच्या उचलीतून ₹{advance} वजा केले.",
}


def crop_words(state: dict[str, Any], code: str | None, lang: str) -> list[str]:
    """Words that must appear for the crop in the target language (any one of them)."""
    if not code:
        return []
    c = state["commodities"][code]
    if lang == "en":
        return [c["name"].lower()]
    local = c["name_mr"] if lang == "mr" else c["name_hi"]
    stem = local.rstrip("ा")  # कांदा → कांद matches कांदे, कांद्याचे
    return [stem, local] + [a for a in c["aliases"] if re.search(r"[ऀ-ॿ]", a)]


LATIN_OK = {"lot", "rs", "mh", "ji"}


def _check(text: str, numbers: list[str], crops: list[str], expect_devanagari: bool,
           names: list[str] = ()) -> list[str]:
    problems = []
    found = set(numbers_in(text))
    missing = [n for n in numbers if n not in found]
    if missing:
        problems.append(f"numbers missing or changed: {', '.join(missing)}")
    plain = normalize_digits(text).casefold()
    if crops and not any(c.casefold() in plain for c in crops):
        problems.append(f"crop word missing (expected one of {', '.join(crops[:3])})")
    lost = [n for n in names if n and n not in text]
    if lost:
        problems.append(f"names changed: {', '.join(lost)}")
    if expect_devanagari:
        if not re.search(r"[ऀ-ॿ]", text):
            problems.append("not in Devanagari script")
        english = [w for w in re.findall(r"[A-Za-z]{3,}", text) if w.casefold() not in LATIN_OK]
        if len(english) > 1:
            problems.append(f"left in English: {', '.join(english[:4])}")
    return problems


def _meaning_check(source: str, candidate: str, lang: str) -> list[str]:
    """Numbers and crop words can be checked in code; meaning can't. The SIE LLM compares the two."""
    from . import llm

    prompt = (f"English source:\n{source}\n\n{LANGUAGE_NAMES[lang]} translation:\n{candidate}\n\n"
              "Does the translation say exactly the same thing as the source: the same facts, quantities, people, "
              "and the same meaning in every sentence (for example 'more than one' must not become 'one', 'net weight' "
              "must not become 'total')? Ignore style and spelling. "
              'Reply with JSON {"same_meaning": true or false, "problem": "short reason or empty"}.')
    try:
        data, _ = llm.read_json(f"check the {LANGUAGE_NAMES[lang]} translation's meaning", prompt)
    except Exception as error:
        return [f"meaning check unavailable: {str(error)[:100]}"]
    if data.get("same_meaning") is True:
        return []
    return [f"meaning changed: {str(data.get('problem') or 'the checker found a difference')[:160]}"]


def _translate_madlad(english: str, lang: str) -> str:
    return sie.generate(model("translate_fast"), f"translate reply to {LANGUAGE_NAMES[lang]} (fast)",
                        f"<2{LANG_TAG[lang]}> {english}", max_new_tokens=400)


def _translate_hymt(english: str, lang: str) -> str:
    return sie.chat(model("translate_good"), f"translate reply to {LANGUAGE_NAMES[lang]}", [{
        "role": "user", "content": f"Translate the following text into {LANGUAGE_NAMES[lang]}. Keep every number "
                                   f"exactly as written. Output only the translation.\n\n{english}"}], max_tokens=500)


GUARD_CONTEXT = "Write a WhatsApp reply from a farm-produce commission agent to a farmer or buyer about their account."


def guard(text: str) -> dict[str, Any]:
    """Qwen3Guard in response-moderation mode: it rates the reply we are about to send. Unsafe blocks it;
    Controversial flags it for the person who approves the case."""
    raw = sie.chat(model("guard"), "guard check before sending",
                   [{"role": "user", "content": GUARD_CONTEXT}, {"role": "assistant", "content": text}], max_tokens=64)
    verdict = re.search(r"Safety:\s*(Safe|Unsafe|Controversial)", raw, re.I)
    label = verdict.group(1).title() if verdict else "Unknown"
    return {"verdict": label, "raw": raw, "passed": label in ("Safe", "Controversial"),
            "review": label != "Safe", "by": model("guard")}


def draft(state: dict[str, Any], kind: str, lang: str, values: dict[str, Any], *, numbers: list[str],
          crop_code: str | None, to: str, money: bool) -> dict[str, Any]:
    """Draft one outgoing message, translated and checked, with the guard's verdict."""
    lang = "hi" if lang == "hinglish" else lang
    values = dict(values)
    adv = values.get("advance")
    for code in ("en", "hi", "mr"):
        values[f"advance_{code}"] = ADVANCE[code].format(advance=adv) if adv else ""
    english = TEMPLATES[kind]["en"].format(**values)
    numbers = [n.replace(",", "") for n in numbers]
    attempts: list[dict[str, Any]] = []
    text, method = english, "English"
    if lang in ("hi", "mr"):
        crops = crop_words(state, crop_code, lang)
        # The translator gets names already in Devanagari, so it copies them instead of guessing a spelling
        # (in testing "Kale" became कल, "Patil" became पटेल).
        source_values = values | {k: values[f"{k}_local"] for k in ("name", "village") if f"{k}_local" in values}
        if f"crop_{lang}" in values:  # likewise the crop: Hy-MT2 writes onion as ऑनियन, madlad as लसूण (garlic)
            source_values["crop_en"] = values[f"crop_{lang}"]
        if "options_src" in values:
            source_values["options_en"] = values["options_src"]
        source = TEMPLATES[kind]["en"].format(**source_values)
        names = [values[k] for k in ("name_local",) if values.get(k)] + values.get("protected", [])
        text = ""
        for name, work in (("madlad400-3b-mt", _translate_madlad), ("Hy-MT2-1.8B", _translate_hymt)):
            try:
                candidate = work(source, lang)
            except Exception as error:
                attempts.append({"model": name, "text": "", "problems": [f"call failed: {str(error)[:120]}"],
                                 "accepted": False})
                continue
            problems = _check(candidate, numbers, crops, expect_devanagari=True, names=names)
            if not problems:
                problems = _meaning_check(source, candidate, lang)
            attempts.append({"model": name, "text": candidate, "problems": problems, "accepted": not problems})
            if not problems:
                text, method = candidate, f"SIE translation ({name}), checked"
                break
        if not text:
            text = TEMPLATES[kind][lang].format(**values)
            method = "hand-written template (translations failed the check)"
            attempts.append({"model": "template", "text": text,
                             "problems": _check(text, numbers, crops, True, names=names), "accepted": True})
    verdict = guard(text)
    return {"to": to, "language": lang, "language_name": LANGUAGE_NAMES[lang], "text": text, "english": english,
            "method": method, "attempts": attempts, "guard": verdict, "money": money,
            "blocked": not verdict["passed"], "review": verdict["review"]}
