import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "urdu_labels"))
import matching, osm

PLACES = osm.parse(open(os.path.join(os.path.dirname(__file__), "pakistan_sample.json"), encoding="utf-8").read())


def near(lat, lon, d=1.0):
    return [p for p in PLACES if abs(p["lat"] - lat) < d and abs(p["lon"] - lon) < d]


@pytest.mark.parametrize("name,lat,lon,urdu,sure", [
    ("Lahore", 31.46, 74.33, "لاہور", True),
    ("LAHORE DISTRICT", 31.46, 74.33, "ضلع لاہور", True),
    ("Lahore Division", 31.46, 74.33, "لاہور ڈویژن", True),
    ("D. G. Khan", 30.45, 70.39, "ڈیرہ غازی خان", True),
    ("D.I.Khan", 31.80, 70.63, "ڈیرہ اسماعیل خان", True),
    ("T.T Singh", 30.93, 72.50, "ٹوبہ ٹیک سنگھ", True),
    ("Rahim Y. Khan", 28.49, 70.29, "رحیم یار خان", True),
    ("Umer Kot", 25.34, 69.73, "عمرکوٹ", True),
    ("Muzaffar Garh", 29.82, 71.13, "مظفر گڑھ", True),
    ("Peshawar", 33.93, 71.60, "پشاور", True),
    ("Shekhupura", 31.71, 74.07, "شیخوپورہ", False),
    ("Bahawal Nagar", 29.58, 73.12, "بہاولنگر", True),
    ("Okara", 30.70, 73.72, "اوکاڑہ", True),
    ("Mirpur", 25.30, 69.18, None, False),          # only Mirpur Khas is near: not the same place
    ("Lahore", 25.30, 68.40, None, False),          # right name, wrong part of the country
    ("Forest", 31.46, 74.33, None, False),
    ("", 31.46, 74.33, None, False),
    ("لاہور", 31.46, 74.33, None, False),
])
def test_find_match(name, lat, lon, urdu, sure):
    got, _, got_sure = matching.find_match(name, near(lat, lon))
    assert got == urdu
    if sure is not None:
        assert got_sure == sure


def test_tidy_and_language():
    assert osm.tidy_urdu("ضلع ڈيره غازى خان") == "ضلع ڈیرہ غازی خان"
    assert osm.tidy_urdu("رسالپور•") == "رسالپور"
    assert osm.looks_urdu("لالہ موسیٰ")
    assert not osm.looks_urdu("گهوڙاٻاري تعلقو")  # Sindhi
    assert not osm.looks_urdu("Khewra")


def test_suggestions():
    by = {p["name_en"]: p for p in PLACES}
    assert by["Zahir Pir"]["suggested"] == "ظاہر پیر" and by["Zahir Pir"]["name_ur"] is None
    assert by["Ghorabari"]["suggested"] is None
    assert by["Lahore"]["suggested"] is None


def test_importance():
    by = {p["name_en"]: p["importance"] for p in PLACES}
    assert by["Islamabad"] == 10 and by["Faisalabad"] > by["Jaranwala"] > by["Pattoki"] > by["Ghorabari"]
