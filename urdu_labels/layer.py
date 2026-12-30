"""Creates the map layer, fills it with places and styles the Urdu labels."""

from qgis.core import (
    QgsCategorizedSymbolRenderer,
    QgsFeature,
    QgsGeometry,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPointXY,
    QgsProject,
    QgsProperty,
    QgsRendererCategory,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor, QFont, QFontDatabase

LAYER_NAME = "Urdu place names"
MARK = "urdu_labels/is_ours"  # hidden note on the layer, so we can find it again

# Towns show at 1:3,000,000 and closer, villages at 1:500,000 and closer.
TOWNS_FROM_SCALE = 3000000
VILLAGES_FROM_SCALE = 500000

# Best looking first. The first one installed on the computer is used.
URDU_FONTS = [
    "Jameel Noori Nastaleeq",
    "Noto Nastaliq Urdu",
    "Urdu Typesetting",
]


def find_urdu_font():
    """Return the name of an installed Urdu font, or None."""
    try:
        installed = QFontDatabase().families()  # QGIS 3
    except TypeError:
        installed = QFontDatabase.families()  # QGIS 4
    for font in URDU_FONTS:
        if font in installed:
            return font
    return None


def find_layer():
    """Return the layer made by an earlier run, or None."""
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(MARK) and layer.fields().indexOf("importance") >= 0:
            return layer
    return None


def create_layer():
    """Make an empty point layer and add it to the project."""
    layer = QgsVectorLayer(
        "Point?crs=EPSG:4326"
        "&field=osm_id:string(20)"
        "&field=name_ur:string(150)"
        "&field=name_en:string(150)"
        "&field=place:string(20)"
        "&field=source:string(20)"
        "&field=suggested:string(150)"
        "&field=importance:double",
        LAYER_NAME,
        "memory",
    )
    layer.setCustomProperty(MARK, True)
    layer.setAttribution("© OpenStreetMap contributors")
    QgsProject.instance().addMapLayer(layer)
    return layer


def add_places(layer, places, typed_names):
    """Add places that are not in the layer yet. Return how many were added."""
    already_there = {f["osm_id"] for f in layer.getFeatures()}
    features = []
    for place in places:
        if place["osm_id"] in already_there:
            continue
        name_ur, source = place["name_ur"], "OpenStreetMap"
        if place["osm_id"] in typed_names:
            name_ur, source = typed_names[place["osm_id"]], "Added by you"
        feature = QgsFeature(layer.fields())
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(place["lon"], place["lat"])))
        feature.setAttributes([
            place["osm_id"], name_ur, place["name_en"], place["place"],
            source, place["suggested"], place["importance"],
        ])
        features.append(feature)
    layer.dataProvider().addFeatures(features)
    layer.updateExtents()
    return len(features)


def missing_places(layer):
    """Return the places that still have no Urdu name. Cities come first."""
    kinds = ["city", "town", "village"]
    missing = [f for f in layer.getFeatures() if not f["name_ur"]]
    return sorted(missing, key=lambda f: (kinds.index(f["place"]), f["name_en"]))


def save_names(layer, names):
    """Write typed names into the layer. `names` is {feature id: Urdu name}."""
    ur = layer.fields().indexOf("name_ur")
    source = layer.fields().indexOf("source")
    layer.dataProvider().changeAttributeValues(
        {fid: {ur: name, source: "Added by you"} for fid, name in names.items()}
    )
    layer.triggerRepaint()


def style_layer(layer, size):
    """Set the dots and the Urdu labels."""
    # The dots are green, because a black dot next to Urdu text can look like a nuqta.
    dot = QgsMarkerSymbol.createSimple(
        {"name": "circle", "color": "#0b7a5b", "outline_color": "white", "size": "1.8"}
    )
    missing = QgsMarkerSymbol.createSimple(
        {"name": "circle", "color": "white", "outline_color": "#d9480f", "outline_width": "0.5", "size": "2"}
    )
    # Zoomed out you see only cities. Towns and villages appear as you zoom in.
    layer.setRenderer(QgsCategorizedSymbolRenderer(
        f"CASE WHEN \"place\" = 'town' AND @map_scale > {TOWNS_FROM_SCALE} THEN 'hidden'"
        f" WHEN \"place\" = 'village' AND @map_scale > {VILLAGES_FROM_SCALE} THEN 'hidden'"
        " WHEN coalesce(\"name_ur\", '') = '' THEN 'missing' ELSE 'ok' END",
        [
            QgsRendererCategory("ok", dot, "Place"),
            QgsRendererCategory("missing", missing, "Urdu name needs checking"),
        ],
    ))

    labels = label_settings(size)

    # Cities get the full size, towns and villages are smaller.
    # If two labels overlap, the more important place stays.
    settings = labels.dataDefinedProperties()
    settings.setProperty(QgsPalLayerSettings.Property.Size, QgsProperty.fromExpression(
        f"{size} * CASE WHEN \"place\" = 'city' THEN 1 WHEN \"place\" = 'town' THEN 0.8 ELSE 0.65 END"
    ))
    settings.setProperty(QgsPalLayerSettings.Property.Priority, QgsProperty.fromField("importance"))
    labels.setDataDefinedProperties(settings)

    # A label may cover a small dot. Otherwise big cities in crowded areas get no label.
    dots = labels.obstacleSettings()
    dots.setIsObstacle(False)
    labels.setObstacleSettings(dots)

    layer.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    layer.setLabelsEnabled(True)
    layer.triggerRepaint()


def label_settings(size):
    """Urdu text with a white edge, so it is readable on any map."""
    text = QgsTextFormat()
    text.setFont(QFont(find_urdu_font() or "Arial"))
    text.setSize(size)
    text.setColor(QColor("#1f2933"))
    halo = QgsTextBufferSettings()
    halo.setEnabled(True)
    halo.setSize(0.8)
    halo.setColor(QColor("white"))
    text.setBuffer(halo)

    labels = QgsPalLayerSettings()
    labels.fieldName = "name_ur"
    labels.setFormat(text)
    labels.dist = 1.5  # gap between dot and text, in millimetres
    return labels
