"""Build the QGIS project (.qgz) from the notebook's GeoJSON exports and run the real qgis2web
Leaflet writer headlessly. Same result as: open the project in QGIS → Web → qgis2web → Export.
Run with:  QT_QPA_PLATFORM=offscreen python3.12 build_qgis_site.py <geojson_dir> <out_dir>
"""
import sys, os, shutil
from collections import OrderedDict
sys.path.insert(0, '/home/claude/plugins'); sys.path.insert(0, '/usr/share/qgis/python/plugins')
from qgis.core import *
from qgis.gui import QgsMapCanvas
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtCore import Qt

GJ, OUT = sys.argv[1], sys.argv[2]
app = QgsApplication([], True); app.initQgis()
project = QgsProject.instance()
project.setCrs(QgsCoordinateReferenceSystem('EPSG:3857'))
project.setTitle('Nabeul | Forest–Road–Urban Graph Mining')
md = project.metadata()
md.setAbstract(
    'Mapped forest road exposure, forest-patch graph and critical road failures in Nabeul (Cap Bon, Tunisia). '
    '8.1% of mapped road length lies inside forests that cover 21.4% of the governorate (ratio 0.38), yet 52.6% '
    'of patches — 85% of forest area — are crossed by at least one road. The critical road bridge (red) cuts 2.24% '
    'of urban–forest pairs; a non-bridge of identical length (blue) cuts none but forces a 4.5 km detour. '
    'Click any feature for its metrics. Road access shown here is MAP-based: it does not prove physical or legal '
    'access, and road crossing does not prove deforestation. Data: FOR_NA32, RTE_NA32, ZU_NA32, adm_na32 (EPSG:32632).')
project.setMetadata(md)


import json, tempfile
WEB = os.path.join(OUT, 'web_layers'); os.makedirs(WEB, exist_ok=True)
DROP = {'forest_patches': ('triangles', 'eucl_to_urban_km', 'split', 'road_access_m', 's4_unusual'),
        'roads_main_types_1_4': ('len_m',)}            # popup-only trimming; full attributes stay in the GPKG


def load(name, title):
    src = json.load(open(os.path.join(GJ, f'{name}.geojson'), encoding='utf-8'))
    for f in src['features']:
        for k in DROP.get(name, ()):
            f['properties'].pop(k, None)
    path = os.path.join(WEB, f'{name}.geojson')
    json.dump(src, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    lyr = QgsVectorLayer(path, title, 'ogr')
    assert lyr.isValid(), name
    project.addMapLayer(lyr)
    return lyr


def line(color, width, style=Qt.PenStyle.SolidLine):
    s = QgsLineSymbol.createSimple({'color': color, 'width': str(width), 'capstyle': 'round'})
    s.symbolLayer(0).setPenStyle(style)
    return s


def fill(color, outline='#333333', ow=0.1, alpha=1.0):
    s = QgsFillSymbol.createSimple({'color': color, 'outline_color': outline, 'outline_width': str(ow)})
    s.setOpacity(alpha)
    return s


KEEP = []                                                        # keep Python refs alive (SIP ownership)


def categorized(lyr, field, cats, maker):
    r = QgsCategorizedSymbolRenderer(field)
    for v, (c, lab) in cats.items():
        sym = maker(c); KEEP.append(sym)
        r.addCategory(QgsRendererCategory(v, sym.clone(), lab))
    lyr.setRenderer(r); KEEP.append(r)


def aliases(lyr, mapping):
    for f, a in mapping.items():
        lyr.setFieldAlias(lyr.fields().indexFromName(f), a)


# Base map (XYZ) ----------------------------------------------------------------------------------
base = QgsRasterLayer('type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0',
                      'OpenStreetMap (base map)', 'wms')
project.addMapLayer(base)

# Layers (bottom → top) ----------------------------------------------------------------------------
outline = load('nabeul_outline', 'Nabeul governorate')
outline.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
    {'color': '0,0,0,0', 'outline_color': '#555555', 'outline_width': '0.6', 'outline_style': 'dash'})))

urban = load('urban_zones', 'Urban zones')
urban.setRenderer(QgsSingleSymbolRenderer(fill('#8c8c8c', '#4d4d4d', 0.1, 0.75)))
aliases(urban, {'zone_id': 'Urban zone ID', 'area_ha': 'Area (ha)', 'road_access_m': 'Point-to-road gap (m)',
                'on_main': 'On main road component (1=yes)'})

forest = load('forest_patches', 'Forest patches · road-access class (S8)')
cls = OrderedDict([
    ('A · crossed by road', ('#b2182b', 'A · crossed by a mapped road')),
    ('B · road ≤ 50 m', ('#ef8a62', 'B · road ≤ 50 m')),
    ('C · road 50–250 m', ('#f7c8a8', 'C · road 50–250 m')),
    ('D · road > 250 m', ('#67a9cf', 'D · road > 250 m')),
    ('E · disconnected', ('#2166ac', 'E · not on main road network'))])
categorized(forest, 'access_class', cls, lambda c: fill(c, '#3b3b3b', 0.06, 0.85))
aliases(forest, {'forest_id': 'Forest ID (FOR_IDE)', 'FOR_TYP': 'FOR_TYP code (no legend)', 'area_ha': 'Area (ha)',
                 'shape_index': 'Shape index (1 = circle)', 'road_in_km': 'Mapped road inside (km)',
                 'road_density': 'Road density (m/ha)', 'crossed_txt': 'Crossed by road',
                 'access_class': 'Road-access class', 'road_access_m': 'Polygon-to-road gap (m)',
                 'net_to_urban_km': 'Network distance to nearest urban zone (km)',
                 'eucl_to_urban_km': 'Straight-line distance to urban (km)', 'detour': 'Detour ratio',
                 'f_degree': 'Forest neighbours < 300 m (degree)', 'clustering': 'Local clustering',
                 'triangles': 'Triangles', 'nb_cross_share': 'Share of neighbours crossed by roads',
                 'cut_by_bridge': 'Isolated by critical bridge (1=yes)',
                 'gcn_pred_density': 'GCN predicted road density (m/ha)', 'split': 'S7 split',
                 's5_profile': 'S5 matched profile', 's4_unusual': 'S4 unusual hinge patch (1=yes)'})

roads_main = load('roads_main_types_1_4', 'Roads · RTE_TYP 1–4 (context)')
categorized(roads_main, 'RTE_TYP', OrderedDict([
    (1, ('#252525', 'RTE_TYP 1')), (2, ('#404040', 'RTE_TYP 2')), (3, ('#636363', 'RTE_TYP 3')),
    (4, ('#969696', 'RTE_TYP 4'))]), lambda c: line(c, 0.5))
aliases(roads_main, {'RTE_IDE': 'Road ID', 'RTE_TYP': 'Road type code (no legend)', 'len_m': 'Length (m)'})

roads_in = load('roads_inside_forests', 'Road sections inside forests (S2)')
roads_in.setRenderer(QgsSingleSymbolRenderer(line('#fdae61', 0.45)))
aliases(roads_in, {'RTE_IDE': 'Road ID', 'RTE_TYP': 'Road type code', 'forest_id': 'Forest ID',
                   'in_len_m': 'Length inside forest (m)'})

gaps = load('s3_candidate_gaps', 'S3 · top-25 candidate forest gaps (Adamic–Adar)')
gaps.setRenderer(QgsSingleSymbolRenderer(line('#1a9850', 1.0, Qt.PenStyle.DashLine)))
aliases(gaps, {'rank': 'Rank', 'forest_a': 'Forest A', 'forest_b': 'Forest B', 'gap_m': 'Gap (m)',
               'adamic_adar': 'Adamic–Adar score', 'common_nb': 'Common neighbours'})

s5 = load('s5_matched_profiles', 'S5 · matched forest profiles + neighbours')
roles = sorted({f['role'] for f in s5.getFeatures()})
pal = {'neighbour — road-crossed': ('#d73027', 0.55), 'neighbour — not crossed': ('#4575b4', 0.55)}
cats = OrderedDict()
for r in roles:
    if r.startswith('S5 profile A'):
        cats[r] = ('#762a83', r)
    elif r.startswith('S5 profile B'):
        cats[r] = ('#e7298a', r)
    else:
        cats[r] = (pal[r][0], r)
categorized(s5, 'role', cats, lambda c: fill(c, '#000000', 0.4, 0.8))
aliases(s5, {'forest_id': 'Forest ID', 'role': 'Role', 'area_ha': 'Area (ha)', 'road_density': 'Road density (m/ha)'})

tb = load('s6_top20_bridges', 'S6 · top-20 critical road bridges')
tb.setRenderer(QgsSingleSymbolRenderer(line('#ff7f00', 1.4)))
aliases(tb, {'rank': 'Rank', 'length_m': 'Length (m)', 'road_id': 'Road ID', 'cut_nodes': 'Road nodes cut off',
             'cut_urban': 'Urban zones cut off', 'cut_forest': 'Forest patches cut off',
             'lost_pairs': 'Lost urban–forest pairs'})

bc = load('s6_bridge_vs_control', 'S6 · critical bridge vs similar-length control')
categorized(bc, 'role', OrderedDict([
    ('critical bridge', ('#e31a1c', 'Critical bridge (cuts 2.24% of pairs)')),
    ('similar-length non-bridge', ('#1f78b4', 'Similar-length non-bridge (0 pairs, 4.5 km detour)'))]),
    lambda c: line(c, 2.6))
aliases(bc, {'role': 'Role', 'length_m': 'Length (m)', 'road_id': 'Road ID', 'lost_pairs': 'Lost urban–forest pairs',
             'lost_pct': 'Lost pairs (%)', 'S_edge': 'Largest-component ratio S_edge'})

junc = load('top_junctions_betweenness', 'S2 · top-15 junctions by betweenness')
m = QgsMarkerSymbol.createSimple({'name': 'circle', 'color': '#6a3d9a', 'outline_color': 'white',
                                  'outline_width': '0.4', 'size': '3.2'})
junc.setRenderer(QgsSingleSymbolRenderer(m))
aliases(junc, {'rank': 'Rank', 'betweenness': 'Betweenness (sampled, k=600)', 'degree': 'Junction degree',
               'dist_forest_m': 'Distance to forest (m)', 'dist_urban_m': 'Distance to urban zone (m)'})

order = [base, outline, urban, forest, roads_main, roads_in, gaps, s5, tb, bc, junc]       # bottom → top
visible = [True, True, True, True, True, False, True, False, True, True, True]
project.write(os.path.join(OUT, 'Nabeul_GraphMining.qgz'))

# qgis2web ----------------------------------------------------------------------------------------
from qgis2web.leafletWriter import LeafletWriter
from qgis2web.configparams import getDefaultParams


class Iface:                                                     # minimal iface for headless export
    def __init__(self, canvas): self._c = canvas
    def mapCanvas(self): return self._c


canvas = QgsMapCanvas()
canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:3857'))
canvas.setLayers(order[::-1])
tr = QgsCoordinateTransform(outline.crs(), QgsCoordinateReferenceSystem('EPSG:3857'), project)
canvas.resize(1400, 900)
canvas.setExtent(tr.transformBoundingBox(outline.extent()).buffered(4000))
canvas.setCanvasColor(QColor('#ffffff'))


class Item:                                                      # mimics QListWidgetItem.text()
    def __init__(self, t): self._t = t
    def text(self): return self._t


def popup_for(lyr, skip=()):
    return OrderedDict((f.name(), 'hidden field' if f.name() in skip else 'inline label - visible with data')
                       for f in lyr.fields())


w = LeafletWriter()
w.layers = order
w.groups = {}
w.collapsedGroup = []
w.popup = [OrderedDict()] + [popup_for(l) for l in order[1:]]
w.visible = visible
w.interactive = [False, False] + [True] * (len(order) - 2)
w.json = [False] * len(order)
w.cluster = [False] * len(order)
w.pbfVectorTile = [(False, None, None)] * len(order)
w.getFeatureInfo = [False] * len(order)
w.baseMap = [True] + [False] * (len(order) - 1)
p = getDefaultParams()
p['Appearance'].update({'Title': 'upper right', 'Abstract': 'lower left', 'Layers list': 'Collapsed',
                        'Measure tool': 'Metric', 'Highlight on hover': True, 'Geolocate user': False,
                        'Address search': 'None', 'Template': 'full-screen',
                        'Layer search': 'Forest patches · road-access class (S8): forest_id',
                        'Search layer': f'{forest.name()}', 'Attribute filter': [Item('access_class: str')]})
from qgis2web.utils import safeName
p['Appearance']['Search layer'] = safeName(forest.name()) + '_' + str(order.index(forest))
p['Data export'].update({'Precision': '6', 'Minify GeoJSON files': True})
p['Scale/Zoom'].update({'Extent': 'Fit to vector layers extent', 'Min zoom level': '8', 'Max zoom level': '18',
                        'Restrict to extent': False})
w.params = p
res = w.write(Iface(canvas), OUT)
print('INDEX', res.index_file)
app.exitQgis()
