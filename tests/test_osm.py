import json, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "urdu_labels"))
import osm

SAMPLE = open(os.path.join(os.path.dirname(__file__), "sample.json"), encoding="utf-8").read()


def test_parse_reads_urdu_and_english():
    places = {p["name_en"]: p for p in osm.parse(SAMPLE)}
    assert places["Lahore"]["name_ur"] == "لاہور"
    assert places["Muridke"]["name_ur"] is None
    assert len(places) == 7  # the unnamed place is skipped


@pytest.mark.parametrize("bad", ["<html>busy</html>", "", '{"remark":"runtime error: Query timed out","elements":[]}'])
def test_bad_answers_give_a_clear_error(bad):
    with pytest.raises(osm.OsmError):
        osm.parse(bad)


def test_query():
    q = osm.build_query(31.2, 73.9, 32.3, 74.7, ["city", "town"])
    assert q == '[out:json][timeout:60];node["place"~"^(city|town)$"](31.20000,73.90000,32.30000,74.70000);out body;'


def test_area_limits():
    osm.check_area(23.6, 60.8, 37.1, 77.9, ["city", "town"])  # all of Pakistan is fine
    with pytest.raises(osm.OsmError):
        osm.check_area(23.6, 60.8, 37.1, 77.9, ["village"])
    with pytest.raises(osm.OsmError):
        osm.check_area(-80, -180, 80, 180, ["city"])


def test_pakistan_query():
    q = osm.build_pakistan_query(["city"])
    assert '["ISO3166-1"="PK"]' in q and '"^(city)$"](area.pk)' in q
