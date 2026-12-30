"""Remembers the Urdu names the user types, so they only type them once."""

import json
import os

from qgis.core import QgsApplication


def _path():
    return os.path.join(QgsApplication.qgisSettingsDirPath(), "urdu_labels_names.json")


def load():
    """Return {OpenStreetMap id: Urdu name}."""
    try:
        with open(_path(), encoding="utf-8") as file:
            return json.load(file)
    except (OSError, ValueError):
        return {}


def add(new_names):
    names = load()
    names.update(new_names)
    with open(_path(), "w", encoding="utf-8") as file:
        json.dump(names, file, ensure_ascii=False, indent=2)
