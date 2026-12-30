"""The main file. It adds the buttons to QGIS and connects the other files."""

import os

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsBlockingNetworkRequest,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCsException,
    QgsProject,
    QgsTask,
)
from qgis.PyQt.QtCore import QByteArray, QUrl, QUrlQuery
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtNetwork import QNetworkRequest
from qgis.PyQt.QtWidgets import QAction

from . import layer as urdu_layer
from . import memory, osm, own_layer
from .dialogs import AddDialog, NamesDialog, OwnLayerDialog

TITLE = "Urdu Labels"


def download(task, query):
    """Send the query to OpenStreetMap. Runs in the background."""
    request = QNetworkRequest(QUrl(osm.SERVER))
    request.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/x-www-form-urlencoded")
    request.setRawHeader(b"Referer", osm.APP_NAME.encode())

    form = QUrlQuery()
    form.addQueryItem("data", bytes(QUrl.toPercentEncoding(query)).decode())
    body = QByteArray(form.query(QUrl.ComponentFormattingOption.FullyEncoded).encode())

    web = QgsBlockingNetworkRequest()
    result = web.post(request, body)
    status = web.reply().attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
    if status in (429, 504):
        raise osm.OsmError("OpenStreetMap is busy. Wait a minute and try again.")
    if result != QgsBlockingNetworkRequest.ErrorCode.NoError:
        raise osm.OsmError(f"OpenStreetMap did not answer: {web.errorMessage()}")
    return osm.parse(bytes(web.reply().content()).decode("utf-8"))


class UrduLabelsPlugin:
    def __init__(self, iface):
        self.iface = iface  # iface is the open QGIS window
        self.actions = []
        self.task = None

    # QGIS calls initGui when the plugin is switched on, and unload when it is switched off.

    def initGui(self):
        icon = QIcon(os.path.join(os.path.dirname(__file__), "icon.svg"))
        self._add_action(icon, "Add Urdu labels", self.add_labels, toolbar=True)
        self._add_action(QIcon(), "Fill in missing names", self.fill_missing, toolbar=False)
        self._add_action(QIcon(), "Urdu names for my layer", self.name_own_layer, toolbar=False)

    def unload(self):
        for action in self.actions:
            self.iface.removePluginMenu(TITLE, action)
            self.iface.removeToolBarIcon(action)
        self.actions = []

    def _add_action(self, icon, text, function, toolbar):
        action = QAction(icon, text, self.iface.mainWindow())
        action.triggered.connect(lambda checked=False: function())
        self.iface.addPluginToMenu(TITLE, action)
        if toolbar:
            self.iface.addToolBarIcon(action)
        self.actions.append(action)

    # Button 1: add labels

    def add_labels(self):
        dialog = AddDialog(self.iface.mainWindow())
        if dialog.exec():
            self.start(dialog.places(), dialog.size.value(), dialog.pakistan.isChecked())

    def start(self, places, size, whole_country=False):
        try:
            if whole_country:
                query = osm.build_pakistan_query(places)
            else:
                box = self._map_view()
                osm.check_area(*box, places)
                query = osm.build_query(*box, places)
        except osm.OsmError as error:
            self._say(str(error), Qgis.MessageLevel.Warning)
            return

        self._download(query, lambda found: self.finish(found, size))

    def finish(self, found, size):
        """Put the downloaded places on the map."""
        if not found:
            self._say("No places found here. Move the map or tick more place types.", Qgis.MessageLevel.Warning)
            return

        layer = urdu_layer.find_layer() or urdu_layer.create_layer()
        added = urdu_layer.add_places(layer, found, memory.load())
        urdu_layer.style_layer(layer, size)

        text = f"Places added: {added}."
        missing = len(urdu_layer.missing_places(layer))
        if missing:
            text += f" Urdu names to check: {missing}. Use Plugins > {TITLE} > Fill in missing names."
        too_far = self.iface.mapCanvas().scale() > urdu_layer.TOWNS_FROM_SCALE
        if too_far and any(place["place"] != "city" for place in found):
            text += " Zoom in to see the towns."
        if not urdu_layer.find_urdu_font():
            text += " For the best look, install a free Urdu font such as Noto Nastaliq Urdu."
        self._say(text, Qgis.MessageLevel.Success)

    def _map_view(self):
        """Return the visible area as south, west, north, east in degrees."""
        canvas = self.iface.mapCanvas()
        to_degrees = QgsCoordinateTransform(
            canvas.mapSettings().destinationCrs(),
            QgsCoordinateReferenceSystem("EPSG:4326"),
            QgsProject.instance(),
        )
        try:
            box = to_degrees.transformBoundingBox(canvas.extent())
        except QgsCsException:
            raise osm.OsmError("Zoom in to your area first.")
        return box.yMinimum(), box.xMinimum(), box.yMaximum(), box.xMaximum()

    # Button 2: fill in missing names

    def fill_missing(self):
        layer = urdu_layer.find_layer()
        if layer is None:
            self._say("Add Urdu labels first.", Qgis.MessageLevel.Info)
            return
        missing = urdu_layer.missing_places(layer)
        if not missing:
            self._say("Every place already has an Urdu name.", Qgis.MessageLevel.Success)
            return
        dialog = NamesDialog(
            "Fill in missing Urdu names",
            "Check the suggested names and correct them if needed. Clear any you are not sure about.",
            ["Place", "Type"],
            [([f["name_en"], f["place"]], f["suggested"] or None) for f in missing],
            parent=self.iface.mainWindow(),
        )
        if dialog.exec():
            self.save_missing(layer, missing, dialog.names())

    def save_missing(self, layer, missing, names):
        urdu_layer.save_names(layer, {missing[row].id(): name for row, name in names.items()})
        memory.add({missing[row]["osm_id"]: name for row, name in names.items()})
        self._say(f"Names saved: {len(names)}.", Qgis.MessageLevel.Success)

    # Button 3: Urdu names for the user's own layer

    def name_own_layer(self):
        layers = [
            layer for layer in QgsProject.instance().mapLayers().values()
            if layer.type() == Qgis.LayerType.Vector and layer.isSpatial() and layer != urdu_layer.find_layer()
        ]
        if not layers:
            self._say("Add a layer with English place names first.", Qgis.MessageLevel.Info)
            return
        dialog = OwnLayerDialog(layers, self.iface.activeLayer(), self.iface.mainWindow())
        if dialog.exec() and dialog.field_box.currentText():
            self.start_own_layer(dialog.layer(), dialog.field_box.currentText(), dialog.size.value())

    def start_own_layer(self, layer, field, size):
        try:
            box = own_layer.extent_in_degrees(layer)
        except QgsCsException:
            self._say("This layer's coordinate system looks wrong. Check it first.", Qgis.MessageLevel.Warning)
            return
        self._download(
            osm.build_names_query(*box),
            lambda places: self.finish_own_layer(layer, field, size, places),
        )

    def finish_own_layer(self, layer, field, size, places):
        matches = own_layer.match_features(layer, field, places, memory.load())
        urdu_names = {fid: urdu for fid, (_, urdu, _, sure) in matches.items() if sure}
        matched = len(urdu_names)

        # Ask about the rest. A name that appears many times is asked only once.
        unsure = sorted({(name, found, urdu) for name, urdu, found, sure in matches.values() if not sure},
                        key=lambda row: (row[1] is None, row[0]))
        if unsure:
            answers = self.ask_about(unsure)
            for fid, (name, urdu, found, sure) in matches.items():
                if not sure and (name, found, urdu) in answers:
                    urdu_names[fid] = answers[(name, found, urdu)]
            memory.add({own_layer.memory_key(row[0]): urdu for row, urdu in answers.items()})

        copy = own_layer.make_copy(layer, urdu_names)
        own_layer.style_copy(copy, layer, size)
        QgsProject.instance().addMapLayer(copy)
        self._say(
            f"Matched {matched} of {len(matches)} names, and you added {len(urdu_names) - matched}. "
            f"See the new layer: {copy.name()}.",
            Qgis.MessageLevel.Success,
        )

    def ask_about(self, unsure):
        """Show the unsure names. Returns {(name, found, suggestion): Urdu name}."""
        dialog = NamesDialog(
            "Check these names",
            "The plugin is not sure about these. Check the suggestions, type the missing ones, "
            "and clear any that are wrong.",
            ["Your name", "Found in OpenStreetMap"],
            [([name, found or "Nothing found"], urdu) for name, found, urdu in unsure],
            no_button="Skip",
            parent=self.iface.mainWindow(),
        )
        return {unsure[row]: urdu for row, urdu in dialog.names().items()} if dialog.exec() else {}

    # Shared helpers

    def _download(self, query, when_done):
        """Get places in the background, then call when_done(places)."""
        self._say("Getting Urdu names from OpenStreetMap...", Qgis.MessageLevel.Info)

        def finished(error, places=None):
            self.iface.messageBar().clearWidgets()
            if error:
                text = str(error) if isinstance(error, osm.OsmError) else f"Something went wrong: {error}"
                self._say(text, Qgis.MessageLevel.Warning)
            else:
                when_done(places)

        self.task = QgsTask.fromFunction("Urdu Labels: get place names", download, query=query, on_finished=finished)
        QgsApplication.taskManager().addTask(self.task)

    def _say(self, text, level):
        self.iface.messageBar().pushMessage(TITLE, text, level, 10)
