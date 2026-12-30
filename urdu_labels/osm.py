"""Asks OpenStreetMap for place names and reads the answer.

Nothing in this file needs QGIS, so it can be tested on its own.
"""

import json
import math
import re

SERVER = "https://overpass-api.de/api/interpreter"

# The server asks every app to say who it is.
APP_NAME = "urdu-labels-qgis-plugin/0.3 (+https://github.com/AmnaManzoor01/urdu-labels)"

# Largest map view we allow, in square degrees. Pakistan is about 230.
# Villages have a small limit because there are thousands of them.
MAX_AREA = 400
MAX_AREA_VILLAGES = 4

PAKISTAN = 'area["ISO3166-1"="PK"]["admin_level"="2"]->.pk;'

# What OpenStreetMap's admin levels mean in Pakistan.
ADMIN_LEVELS = {"4": "province", "5": "division", "6": "district", "7": "tehsil"}

# Some names are typed with Arabic letters that look the same as the Urdu ones.
ARABIC_TO_URDU = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ه": "ہ"})
URDU_LETTERS = set("اآأؤئءبپتٹثجچحخدڈذرڑزژسشصضطظعغفقکگلمنںوہۂۃھیےۓ")


class OsmError(Exception):
    """A problem we can explain to the user in plain words."""


# Writing the request

def check_area(south, west, north, east, places):
    """Stop early if the map view is too big for the server."""
    area = (north - south) * (east - west)
    if "village" in places and area > MAX_AREA_VILLAGES:
        raise OsmError("Zoom in closer to load villages, or untick Villages.")
    if area > MAX_AREA:
        raise OsmError("This map view is too big. Zoom in to your area first.")


def _box(south, west, north, east):
    return f"({south:.5f},{west:.5f},{north:.5f},{east:.5f})"


def build_query(south, west, north, east, places):
    """Places in the visible area. The request is in Overpass QL, the server's own language."""
    kinds = "|".join(places)
    return f'[out:json][timeout:60];node["place"~"^({kinds})$"]{_box(south, west, north, east)};out body;'


def build_pakistan_query(places):
    """Places inside the border of Pakistan, wherever the map is zoomed."""
    kinds = "|".join(places)
    return f'[out:json][timeout:90];{PAKISTAN}node["place"~"^({kinds})$"](area.pk);out body;'


def build_names_query(south, west, north, east):
    """Everything we can match the user's own layer against.

    That is all cities, towns, tehsils, districts, divisions and provinces of Pakistan.
    Villages are added only if the layer covers a small area.
    """
    query = (
        f'[out:json][timeout:120];{PAKISTAN}'
        'node["place"~"^(city|town)$"](area.pk);out body;'
        'rel["boundary"="administrative"]["admin_level"~"^[4-7]$"](area.pk);out tags center;'
    )
    if (north - south) * (east - west) <= MAX_AREA_VILLAGES:
        query += f'node["place"="village"]{_box(south, west, north, east)}(area.pk);out body;'
    return query


# Reading the answer

def tidy_urdu(text):
    """Swap look-alike Arabic letters for Urdu ones and drop stray symbols."""
    text = text.translate(ARABIC_TO_URDU)
    text = re.sub(r"[•*\u200e\u200f]", "", text).replace("\u200c ", " ")
    return " ".join(text.split())


def looks_urdu(text):
    """True if every letter is in the Urdu alphabet. Sindhi and Pashto letters fail this."""
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and all(c in URDU_LETTERS for c in letters)


def importance(tags):
    """Score from 0 to 10. When two labels overlap, the higher score stays."""
    if tags.get("capital") == "yes":
        return 10.0
    place = tags.get("place")
    if place != "city":
        return 3.0 if place == "town" else 1.0
    digits = re.sub(r"\D", "", tags.get("population", ""))
    people = max(int(digits or 0), 10000)
    return round(min(5 + (math.log10(people) - 4) * 1.7, 9.9), 1)


def parse(text):
    """Turn the server's answer into a simple list of places."""
    try:
        data = json.loads(text)
    except ValueError:
        raise OsmError("OpenStreetMap sent an answer the plugin can't read. Try again in a minute.")

    # The server can run out of time and still answer "OK" with half the data.
    if "error" in data.get("remark", ""):
        raise OsmError("OpenStreetMap ran out of time. Try again in a minute, or zoom in.")

    places = []
    for item in data.get("elements", []):
        tags = item.get("tags", {})
        point = item.get("center", item)  # districts have a centre, places are points
        if "lat" not in point:
            continue
        local_name = tidy_urdu(tags.get("name", ""))
        name_en = tags.get("name:en") or local_name
        name_ur = tidy_urdu(tags.get("name:ur", ""))
        if not name_en and not name_ur:
            continue

        # Often the main name is in Urdu but nobody marked it as Urdu.
        # We only suggest it, because it could be another language.
        suggested = local_name if not name_ur and looks_urdu(local_name) else None

        places.append({
            "osm_id": str(item["id"]),
            "name_ur": name_ur or None,
            "name_en": name_en,
            "place": ADMIN_LEVELS.get(tags.get("admin_level")) if item["type"] == "relation" else tags.get("place", ""),
            "suggested": suggested,
            "importance": importance(tags),
            "lon": point["lon"],
            "lat": point["lat"],
        })
    return places
