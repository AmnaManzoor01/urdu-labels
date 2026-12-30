"""QGIS looks for this function when it loads the plugin."""


def classFactory(iface):
    from .plugin import UrduLabelsPlugin

    return UrduLabelsPlugin(iface)
