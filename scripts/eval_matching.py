"""Measure farmer matching: how often the agent picks the right farmer, asks when it should, and pays the wrong one.

A synthetic roster of ~50 farmers with real-world name collisions (common first names and surnames, same
village), and messy queries generated from it: Devanagari script, nicknames, alternative spellings and
father's names. Each query has a known right answer: one farmer, or "ask" when the details fit several.

Compares three matchers on the same queries:
  1. Hisaab-AI: Qwen3-Reranker-4B (SIE) + first-name, village and father checks + margin → match or ask
  2. Same rules, but plain fuzzy string similarity instead of the reranker
  3. Reranker alone: always take the top-scoring farmer, no rules

    python scripts/eval_matching.py            # the set used while building
    python scripts/eval_matching.py --seed 21  # a fresh, unseen roster and query set
"""

from __future__ import annotations

import json
import random
import sys
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from hisaab import ledger, match, sie  # noqa: E402
from hisaab.config import model  # noqa: E402

SEED = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 7

FIRST = {"Ramesh": "रमेश", "Suresh": "सुरेश", "Sanjay": "संजय", "Santosh": "संतोष", "Ganesh": "गणेश",
         "Mahesh": "महेश", "Prakash": "प्रकाश", "Vijay": "विजय", "Anil": "अनिल", "Sunil": "सुनील"}
SUR = {"Patil": "पाटील", "Pawar": "पवार", "Jadhav": "जाधव", "Shinde": "शिंदे", "Kale": "काळे",
       "More": "मोरे", "Gaikwad": "गायकवाड", "Bhosale": "भोसले", "Thorat": "थोरात"}
VILLAGE = {"Shirur": "शिरूर", "Junnar": "जुन्नर", "Yeola": "येवला", "Rahuri": "राहुरी", "Sangamner": "संगमनेर"}
FATHER = {"Bhausaheb": "भाऊसाहेब", "Dattatray": "दत्तात्रय", "Vitthal": "विठ्ठल", "Shankar": "शंकर",
          "Maruti": "मारुती", "Pandurang": "पांडुरंग", "Kisan": "किसन", "Raghunath": "रघुनाथ"}
# How people actually type these names on WhatsApp.
SPELLING = {"Ramesh": "Rames", "Suresh": "Suresh", "Sanjay": "Sanjai", "Santosh": "Santos", "Ganesh": "Ganesha",
            "Mahesh": "Mahes", "Prakash": "Parkash", "Vijay": "Vijai", "Anil": "Aneel", "Sunil": "Suneel",
            "Patil": "Patel", "Pawar": "Powar", "Jadhav": "Jadav", "Shinde": "Shindey", "Kale": "Kaale",
            "More": "Mhore", "Gaikwad": "Gaekwad", "Bhosale": "Bhosle", "Thorat": "Thorath"}


def roster() -> dict[str, dict]:
    rng = random.Random(SEED)
    farmers = dict(ledger.seed_state()["farmers"])
    seen = {(f["name"], f["village"], f["father_name"]) for f in farmers.values()}
    n = 300
    while len(farmers) < 50:
        first, sur = rng.choice(list(FIRST)), rng.choice(list(SUR)[:5] if rng.random() < .6 else list(SUR))
        village, father = rng.choice(list(VILLAGE)), rng.choice(list(FATHER))
        if (f"{first} {sur}", village, father) in seen:
            continue
        seen.add((f"{first} {sur}", village, father))
        n += 1
        farmers[f"F-{n}"] = {"farmer_id": f"F-{n}", "name": f"{first} {sur}", "name_local": f"{FIRST[first]} {SUR[sur]}",
                             "father_name": father, "father_local": FATHER[father], "nicknames": [],
                             "village": village, "village_local": VILLAGE[village], "phone": "",
                             "language": "mr", "advance_outstanding": 0.0}
    return farmers


def fits(f: dict, first: str, sur: str | None, village: str, father: str | None) -> bool:
    return (f["name"].split()[0] == first and (sur is None or f["name"].split()[1] == sur)
            and f["village"] == village and (father is None or f["father_name"] == father))


def queries(farmers: dict[str, dict]) -> list[dict]:
    rng = random.Random(SEED + 4)
    out = []
    targets = [f for f in farmers.values() if f["name"].split()[0] in FIRST and f["name"].split()[1] in SUR]
    for f in rng.sample(targets, 25):
        first, sur = f["name"].split()
        v, fa = f["village"], f["father_name"]
        forms = [
            ("Latin name + village", f"{first} {sur}", v, None, sur, None),
            ("Devanagari + 'from village'", f"{FIRST[first]} {SUR[sur]}", VILLAGE[v] + "हून", None, sur, None),
            ("first name + 'bhau', no surname", f"{first} bhau", v, None, None, None),
            ("WhatsApp spelling", f"{SPELLING[first]} {SPELLING[sur]}", v, None, sur, None),
            ("name + father's name", f"{first} {sur}", v, fa, sur, fa),
        ]
        for form, name, village, father, want_sur, want_father in forms:
            fitting = [x["farmer_id"] for x in farmers.values() if fits(x, first, want_sur, v, want_father)]
            out.append({"form": form, "name": name, "village": village, "father": father, "truth": f["farmer_id"],
                        "expect": fitting[0] if len(fitting) == 1 else "ask",
                        "text": " ".join(x for x in (name, father and f"son of {father}", village) if x)})
    return out


def fuzzy_score(farmers: list[dict]):
    """Stand-in for the reranker: best string similarity of the query to each farmer's names and village."""
    by_doc = {match.farmer_doc(f): f for f in farmers}

    def score(_model, _purpose, query, docs, instruction=None):
        out = []
        for d in docs:
            f = by_doc[d]
            names = [f["name"], f["name_local"], *f["nicknames"]]
            s = max(SequenceMatcher(None, query.lower(), f"{n} {f['village']}".lower()).ratio() for n in names)
            out.append(s)
        return out
    return score


def judge(result: dict, q: dict) -> str:
    got = result["farmer_id"] if result["status"] == "matched" else "ask"
    if got == q["expect"]:
        return "right"
    if got == "ask":
        return "asked unnecessarily"
    return "WRONG FARMER"


def main() -> int:
    farmers = roster()
    state = {"farmers": farmers, "lots": {}}
    qs = queries(farmers)
    real_score = sie.score
    tallies: dict[str, dict[str, int]] = {}
    per_form: dict[str, dict[str, int]] = {}
    for label in ("Hisaab-AI (reranker + rules)", "Same rules, fuzzy string match", "Reranker alone, no rules"):
        t = tallies.setdefault(label, {"right": 0, "asked unnecessarily": 0, "WRONG FARMER": 0})
        sie.score = fuzzy_score(list(farmers.values())) if "fuzzy" in label else real_score
        for q in qs:
            if "alone" in label:
                query = " ".join(x for x in (q["name"], q["father"], q["village"]) if x)
                docs = list(farmers.values())
                scores = real_score(model("rerank"), "match the farmer to the ledger", query,
                                    [match.farmer_doc(f) for f in docs], instruction=match.FARMER_INSTRUCTION)
                top = docs[max(range(len(docs)), key=scores.__getitem__)]
                result = {"status": "matched", "farmer_id": top["farmer_id"]}
            else:
                result = match.match_farmer(state, name=q["name"], father=q["father"], village=q["village"],
                                            text=q["text"])
            verdict = judge(result, q)
            t[verdict] += 1
            if label.startswith("Hisaab"):
                p = per_form.setdefault(q["form"], {"right": 0, "total": 0})
                p["right"] += verdict == "right"
                p["total"] += 1
                if verdict != "right":
                    print(f"  miss [{q['form']}] {q['name']} / {q['village']} / {q['father']} → expected "
                          f"{q['expect']}, got {result['farmer_id'] or result['status']}")
    sie.score = real_score

    n = len(qs)
    asks = sum(q["expect"] == "ask" for q in qs)
    print(f"\n{len(farmers)} farmers, {n} queries ({asks} where the right answer is to ask)\n")
    print(f"{'Matcher':<34} {'Right':>8} {'Asked unnecessarily':>21} {'Wrong farmer':>14}")
    for label, t in tallies.items():
        print(f"{label:<34} {t['right'] / n:>8.0%} {t['asked unnecessarily'] / n:>21.0%} {t['WRONG FARMER'] / n:>14.0%}")
    print("\nHisaab-AI by query type:")
    for form, p in per_form.items():
        print(f"  {form:<34} {p['right']}/{p['total']}")
    out = Path(__file__).resolve().parent.parent / "data" / f"eval_matching_seed{SEED}.json"
    out.write_text(json.dumps({"farmers": len(farmers), "queries": n, "should_ask": asks, "results": tallies,
                               "hisaab_by_form": per_form}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
