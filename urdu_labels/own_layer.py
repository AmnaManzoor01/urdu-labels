"""Adds Urdu names to a layer the user already has."""

from qgis.core import (
    NULL,
    Qgis,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsMemoryProviderUtils,
    QgsPointXY,
    QgsProject,
    QgsSpatialIndex,
    QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QMetaType, QVariant

from . import matching
from .layer import label_settings

NEW_FIELD = "name_ur"

# A place must be inside the shape, or this close to it, in degrees. 0.2 is about 20 km.
MAX_DISTANCE = 0.2

TEXT = QMetaType.Type.QString if Qgis.versionInt() >= 33800 else QVariant.String


def _to_degrees(layer):
    return QgsCoordinateTransform(
        layer.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance()
    )


def extent_in_degrees(layer):
    """Return the layer's area as south, west, north, east."""
    box = _to_degrees(layer).transformBoundingBox(layer.extent())
    return box.yMinimum(), box.xMinimum(), box.yMaximum(), box.xMaximum()


def match_features(layer, field, places, typed_names):
    """Match every feature. Returns {feature id: (name, Urdu, found name, sure)}."""
    points = [QgsGeometry.fromPointXY(QgsPointXY(p["lon"], p["lat"])) for p in places]
    index = QgsSpatialIndex()  # makes "what is near this shape?" fast
    for number, point in enumerate(points):
        feature = QgsFeature(number)
        feature.setGeometry(point)
        index.addFeature(feature)

    to_degrees = _to_degrees(layer)
    matches = {}
    for feature in layer.getFeatures():
        name = feature[field]
        if name is None or name == NULL or not str(name).strip():
            continue
        name = str(name).strip()

        nearby = []
        shape = QgsGeometry(feature.geometry())
        if not shape.isNull():
            shape.transform(to_degrees)
            for number in index.intersects(shape.boundingBox().buffered(MAX_DISTANCE)):
                if shape.distance(points[number]) <= MAX_DISTANCE:
                    nearby.append(places[number])

        urdu, found, sure = matching.find_match(name, nearby)
        remembered = typed_names.get(memory_key(name))
        if remembered and not sure:
            urdu, found = remembered, "You typed this before"
        matches[feature.id()] = (name, urdu, found, sure)
    return matches


def memory_key(name):
    return "name:" + name.lower()


def make_copy(layer, urdu_names):
    """Copy the layer and add the Urdu column. The user's own layer is never changed."""
    fields = QgsFields(layer.fields())
    column = fields.indexOf(NEW_FIELD)
    if column < 0:
        fields.append(QgsField(NEW_FIELD, TEXT, "string", 150))

    copy = QgsMemoryProviderUtils.createMemoryLayer(
        f"{layer.name()} (Urdu)", fields, layer.wkbType(), layer.crs()
    )
    features = []
    for original in layer.getFeatures():
        values = original.attributes()
        urdu = urdu_names.get(original.id())
        if column < 0:
            values.append(urdu)
        elif not values[column]:  # keep Urdu names the user already had
            values[column] = urdu
        feature = QgsFeature(copy.fields())
        feature.setGeometry(original.geometry())
        feature.setAttributes(values)
        features.append(feature)
    copy.dataProvider().addFeatures(features)
    copy.updateExtents()
    return copy


def style_copy(copy, layer, size):
    """Keep the colours of the original layer and label it in Urdu."""
    copy.setRenderer(layer.renderer().clone())
    copy.setOpacity(layer.opacity())
    labels = label_settings(size)
    if copy.geometryType() != Qgis.GeometryType.Point:
        labels.placement = Qgis.LabelPlacement.Horizontal  # inside the shape
    copy.setLabeling(QgsVectorLayerSimpleLabeling(labels))
    copy.setLabelsEnabled(True)
