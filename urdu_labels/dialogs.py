"""The small windows of the plugin."""

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class AddDialog(QDialog):
    """Asks which places to load and how big the labels should be."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Urdu labels")

        self.map_view = QRadioButton("The area I see on the map")
        self.pakistan = QRadioButton("All of Pakistan")
        self.map_view.setChecked(True)
        self.pakistan.toggled.connect(self._area_changed)

        self.boxes = {
            "city": QCheckBox("Cities"),
            "town": QCheckBox("Towns"),
            "village": QCheckBox("Villages (zoom in first)"),
        }
        self.boxes["city"].setChecked(True)
        self.boxes["town"].setChecked(True)

        self.size = QSpinBox()
        self.size.setRange(6, 60)
        self.size.setValue(16)

        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Label size for cities"))
        size_row.addWidget(self.size)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add labels")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Where?"))
        layout.addWidget(self.map_view)
        layout.addWidget(self.pakistan)
        layout.addSpacing(8)
        layout.addWidget(QLabel("Which places?"))
        for box in self.boxes.values():
            layout.addWidget(box)
            box.toggled.connect(self._update_button)
        layout.addLayout(size_row)
        layout.addWidget(self.buttons)

    def _area_changed(self):
        """There are too many villages to load for the whole country."""
        whole_country = self.pakistan.isChecked()
        self.boxes["village"].setEnabled(not whole_country)
        if whole_country:
            self.boxes["village"].setChecked(False)

    def _update_button(self):
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(bool(self.places()))

    def places(self):
        return [kind for kind, box in self.boxes.items() if box.isChecked()]


class OwnLayerDialog(QDialog):
    """Asks which layer to use and which column holds the English names."""

    def __init__(self, layers, current=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Urdu names for my layer")
        self.layers = layers

        self.layer_box = QComboBox()
        self.layer_box.addItems([layer.name() for layer in layers])
        self.field_box = QComboBox()
        self.layer_box.currentIndexChanged.connect(self._fill_fields)
        if current in layers:
            self.layer_box.setCurrentIndex(layers.index(current))
        self._fill_fields()

        self.size = QSpinBox()
        self.size.setRange(6, 60)
        self.size.setValue(12)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Find Urdu names")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        form = QFormLayout(self)
        form.addRow("Layer", self.layer_box)
        form.addRow("Column with English names", self.field_box)
        form.addRow("Label size", self.size)
        form.addRow(QLabel("You get a copy with a new name_ur column. Your layer is not changed."))
        form.addRow(self.buttons)

    def layer(self):
        return self.layers[self.layer_box.currentIndex()]

    def _fill_fields(self):
        """List the text columns and pick the one that looks most like a name."""
        fields = [f.name() for f in self.layer().fields() if not f.isNumeric() and not f.isDateOrTime()]
        self.field_box.clear()
        self.field_box.addItems(fields)
        for clue in ("name_en", "adm3_en", "adm2_en", "adm1_en", "name", "district", "tehsil"):
            for number, field in enumerate(fields):
                if clue in field.lower():
                    self.field_box.setCurrentIndex(number)
                    return


class NamesDialog(QDialog):
    """A table where the user checks or types Urdu names.

    `rows` is a list of (texts for the first columns, suggested Urdu name or None).
    """

    def __init__(self, title, hint, headers, rows, no_button="Cancel", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 460)

        self.last = len(headers)  # the Urdu column comes after the others
        self.table = QTableWidget(len(rows), self.last + 1)
        self.table.setHorizontalHeaderLabels(headers + ["Urdu name"])
        self.table.horizontalHeader().setStretchLastSection(True)
        for row, (texts, suggestion) in enumerate(rows):
            for column, text in enumerate(texts):
                cell = QTableWidgetItem(text)
                cell.setFlags(Qt.ItemFlag.ItemIsEnabled)  # these columns can't be edited
                self.table.setItem(row, column, cell)
            urdu = QTableWidgetItem(suggestion or "")
            urdu.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, self.last, urdu)
        self.table.resizeColumnsToContents()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(no_button)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        hint_label = QLabel(hint)
        hint_label.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.addWidget(hint_label)
        layout.addWidget(self.table)
        layout.addWidget(buttons)

    def names(self):
        """Return {row number: Urdu name} for every row that is filled in."""
        texts = [self.table.item(row, self.last).text().strip() for row in range(self.table.rowCount())]
        return {row: text for row, text in enumerate(texts) if text}
