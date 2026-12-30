"""Decides which OpenStreetMap place a name in the user's layer belongs to.

Nothing in this file needs QGIS, so it can be tested on its own.
"""

import re
import unicodedata
from difflib import SequenceMatcher

# Below this similarity we don't even suggest a match. 1.0 means identical.
MIN_SIMILARITY = 0.8

SHORT_FORMS = [
    (r"\bd\W*g\W*khan\b", "dera ghazi khan"),
    (r"\bd\W*i\W*khan\b", "dera ismail khan"),
    (r"\br(ahim)?\W*y\W*khan\b", "rahim yar khan"),
    (r"\bt\W*t\W*singh\b", "toba tek singh"),
    (r"\bm\W*b\W*din\b", "mandi bahauddin"),
]

# Words that say what a place is. Urdu puts most of them in front of the name.
BEFORE = {"district": "ضلع", "tehsil": "تحصیل", "taluka": "تعلقہ"}
AFTER = {"division": "ڈویژن"}

# If one name fits several places, the first kind in this list wins.
ORDER = ["city", "district", "tehsil", "town", "division", "province", "village"]


def simplify(name):
    """'D.G. Khan District' and 'Dera Ghazi Khan' both become 'deraghazikhan'."""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    for pattern, full in SHORT_FORMS:
        name = re.sub(pattern, full, name)
    words = re.findall(r"[a-z0-9]+", name)
    kinds = set(BEFORE) | set(AFTER) | {"city"}
    return "".join(word for word in words if word not in kinds)


def urdu_like(name, urdu):
    """Give the Urdu name the same form as the user's name.

    'Lahore' gets 'لاہور' and 'Lahore District' gets 'ضلع لاہور'.
    """
    words = [w for w in urdu.split() if w not in BEFORE.values() and w not in AFTER.values()]
    base = " ".join(words) or urdu
    asked = re.findall(r"[a-z]+", name.lower())
    for word, urdu_word in BEFORE.items():
        if word in asked:
            return f"{urdu_word} {base}"
    for word, urdu_word in AFTER.items():
        if word in asked:
            return f"{base} {urdu_word}"
    return base


def find_match(name, nearby):
    """Compare a name with the places near it.

    Returns (Urdu name, OpenStreetMap's English name, sure). The first two are None if nothing fits.
    """
    wanted = simplify(name)
    if not wanted:
        return None, None, False

    # Confirmed Urdu names go first, so they win when two places fit equally well.
    def rank(place):
        kind = ORDER.index(place["place"]) if place["place"] in ORDER else len(ORDER)
        return place["name_ur"] is None, kind

    best, best_score = None, 0
    for place in sorted(nearby, key=rank):
        if not (place["name_ur"] or place["suggested"]):
            continue
        score = SequenceMatcher(None, wanted, simplify(place["name_en"])).ratio()
        if score > best_score:
            best, best_score = place, score

    if best is None or best_score < MIN_SIMILARITY:
        return None, None, False
    urdu = urdu_like(name, best["name_ur"] or best["suggested"])
    sure = best_score == 1 and best["name_ur"] is not None
    return urdu, best["name_en"], sure
