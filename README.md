# Urdu Labels

A QGIS plugin that adds Urdu place names to your map, or to your own layer.

It loads cities, towns and villages and labels them in Urdu, either for the area you see on the map or for all of Pakistan. The names come from OpenStreetMap. If a name is missing, you can type it in once and the plugin remembers it.

Works in QGIS 3.34 and newer, including QGIS 4. Needs an internet connection.

![Urdu city names on a map of Pakistan](images/pakistan.png)

## Install

1. Download this repository and zip the `urdu_labels` folder.
2. In QGIS, open **Plugins > Manage and Install Plugins > Install from ZIP**.
3. Choose that zip file and click **Install Plugin**.

## Add Urdu labels to a map

1. Click the green Urdu Labels button, or use **Plugins > Urdu Labels > Add Urdu labels**.
2. Choose the area you see on the map, or all of Pakistan.
3. Tick the places you want and click **Add labels**. Zoomed out, you see only cities. Towns and villages appear as you zoom in.
4. Orange circles are places whose Urdu name needs checking. Use **Plugins > Urdu Labels > Fill in missing names**. Where OpenStreetMap has a name in Urdu letters that nobody marked as Urdu, the plugin suggests it.

## Add Urdu names to your own layer

Use this for a layer that has English place names, such as districts, tehsils or cities.

1. Open **Plugins > Urdu Labels > Urdu names for my layer**.
2. Choose the layer and the column with the English names.
3. Check the names the plugin is not sure about, and type the missing ones.

You get a copy of the layer with a new `name_ur` column. Your own layer is not changed.

A name is matched only if it looks the same and the place is inside your shape or within about 20 km of it. So Mirpur in Azad Kashmir is not confused with Mirpur Khas in Sindh. Short forms such as D.G. Khan and T.T. Singh are understood.

## Keep your work

New layers are temporary. To keep one, right-click the layer and choose **Make Permanent**.

For the best look, install a free Nastaliq font such as Noto Nastaliq Urdu.

## How the code works

| File | What it does |
| --- | --- |
| `metadata.txt` | Name, version and author. QGIS reads this first. |
| `__init__.py` | The entry point. QGIS calls `classFactory` to start the plugin. |
| `plugin.py` | Adds the buttons and connects everything. Start reading here. |
| `osm.py` | Writes the request to OpenStreetMap and reads the answer. |
| `layer.py` | Creates the point layer and styles the Urdu labels. |
| `own_layer.py` | Adds Urdu names to a copy of your own layer. |
| `matching.py` | Decides which place a name belongs to. |
| `dialogs.py` | The small windows. |
| `memory.py` | Saves the names you type. |

What happens when you click **Add labels**: `plugin.py` checks which area you chose, `osm.py` writes the request, QGIS downloads the answer in the background, and `layer.py` puts the places on the map.

## Limits

- Villages load only when you are zoomed in, because there are thousands of them.
- It matches place names only. It does not translate other words.
- Names are as good as OpenStreetMap. Check them before you print a map.

## Credits

Place names: © OpenStreetMap contributors, ODbL. Keep this credit on maps you publish.

Licence: GPL version 2 or later.

Built by Amna Manzoor with help from Claude, an AI assistant.
