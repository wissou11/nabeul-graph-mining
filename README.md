# Nabeul | Forest–Road–Urban Graph Mining

## 🌍 Live interactive map → **[https://nabeul-graph-mining.netlify.app](https://nabeul-graph-mining.netlify.app)**

> Interactive web map built with **QGIS + qgis2web (Leaflet)**. Click any forest, road bridge or junction to see its graph-mining metrics. You can also filter forests by road-access class or search a forest ID.

![Overview of the web map](screenshots/01_overview.png)

---

## 📌 Project summary

This project studies how **forest patches, the road network and urban zones** are connected in the governorate of **Nabeul (Cap Bon, Tunisia)**. It uses graph mining (NetworkX, PyTorch) and GIS (GeoPandas, QGIS).

| Key result | Value |
|---|---|
| Road length inside forests | **687 km / 8 461 km (8.1 %)**, while forests cover **21.4 %** of Nabeul |
| Forest patches crossed by a mapped road | **52.6 %**, holding **85 %** of forest area |
| Forest patch graph (gap < 300 m) | 1 345 nodes · 3 263 edges · transitivity **42×** a degree-preserving null model |
| Best link predictor on hard negatives | **Adamic–Adar, ROC-AUC 0.78** (distance alone scores 0.71) |
| Critical road bridge | cuts **2.24 %** of urban–forest pairs, but S_edge only drops to 0.997 |
| Similar-length non-bridge (control) | 0 pairs lost, but a **4.5 km detour** |
| Median road distance forest → nearest town | **3.54 km** (detour ratio 1.84) |

> ⚠️ Map-based results only: a road crossing a forest does **not** prove deforestation, and mapped access does **not** prove physical or legal access. The data has no dates.

---

## 🗂️ Repository structure

```
├── NabeulGraphMining.ipynb      # Executed notebook: S1–S8 + export, with interpretations
├── site/                        # qgis2web website (deployed on Netlify)
│   └── index.html
├── qgis/
│   ├── Nabeul_GraphMining.qgz   # Styled QGIS project (open in QGIS 3.34+)
│   ├── web_layers/              # GeoJSON layers used by the project
│   └── build_qgis_site.py       # Headless PyQGIS + qgis2web export script
├── outputs/
│   ├── nabeul_graph_mining_32632.gpkg   # All results, EPSG:32632 (11 layers)
│   └── geojson_4326/                    # Web copies, EPSG:4326
├── screenshots/
└── netlify.toml                 # Netlify publishes the site/ folder
```

---

## 🧠 Methods and techniques

| Step | What was done | Techniques / tools |
|---|---|---|
| **Setup** | Missing `.prj` files detected; the extent was checked against UTM 32N and **EPSG:32632** was assigned (no reprojection). Geometries were repaired. | GeoPandas, Shapely `make_valid`, CRS sanity checks |
| **S1 — Road graph** | Roads snapped to a 0.1 m grid and noded; nodes = junctions, edges = road sections weighted in metres. Forests and towns attached to their nearest road point. | `shapely.union_all(grid_size)`, `STRtree`, NetworkX |
| **S2 — Road pressure** | Exact road length inside each forest; road density in m/ha; enrichment by road code; junction **betweenness**. | `gpd.sjoin` + `intersection.length`, sampled `betweenness_centrality` (k = 600) |
| **S3 — Link prediction** | Forest patch graph (gap < 300 m); 20 % of edges hidden; **CN, Jaccard, Adamic–Adar** compared with a distance baseline, on random and on **hard (300–1 000 m) negatives**. | `STRtree.query(dwithin)`, ROC-AUC, average precision |
| **S4 — Motifs** | Triangles, transitivity, clustering vs **30 degree-preserving random graphs**; detection of a low-clustering "hinge" patch. | `nx.triangles`, `double_edge_swap`, z-scores |
| **S5 — Matched profiles** | Random walk; two patches with equal degree and equal road status but opposite neighbourhoods. | Neighbour vectors, cosine similarity |
| **S6 — Road failure** | All 10 759 bridges scored in one pass with a **bridge tree** (2-edge-connected blocks); the best one was then checked by brute-force removal and compared with a similar-length non-bridge. | `nx.bridges`, subtree sums, S_edge, lost pairs, detour |
| **S7 — GNN** | 1-hop / 2-hop graph signals; **MLP vs 2-layer GCN** vs median baseline; **spatial split** (eastern 20 % held out); 5 seeds. | PyTorch, sparse normalised adjacency, early stopping |
| **S8 — Synthesis** | Typed forest–road–urban graph; road distance from every forest to the nearest town; road-access classes A–E. | `multi_source_dijkstra_path_length`, Kruskal–Wallis |
| **Web map** | GPKG (EPSG:32632) + GeoJSON (EPSG:4326) → styled QGIS project → **qgis2web** Leaflet site with pop-ups, legend, search and attribute filter. | QGIS 3.34, qgis2web 5.0, Leaflet, Netlify |

---

## 📸 Screenshots

| Layer list and legend | Forest pop-up |
|---|---|
| ![Layers](screenshots/02_layers_legend.png) | ![Popup](screenshots/03_forest_popup.png) |

**Critical road bridge (S6):** the bridge, the top-20 bridges (orange) and the forest access classes around them.
![Critical bridge](screenshots/04_critical_bridge.png)

**Notebook output:** forest road-access classes (left) and the forest patches isolated by the critical bridge (right).
![Notebook preview](screenshots/05_notebook_preview.png)

---

## ▶️ How to reproduce

1. Open `NabeulGraphMining.ipynb` in **Google Colab** → *Runtime → Run all*.
2. When asked, upload `Nabeul_Source_UTM32N.zip` (course data, not included in this repository).
3. The notebook writes `nabeul_outputs/` (GPKG + GeoJSON).
4. Open `qgis/Nabeul_GraphMining.qgz` in QGIS → *Web → qgis2web → Export* to rebuild the site.

Runtime: about 5 minutes on Colab (the S2 betweenness step is the slowest).

---

## ⚠️ Limitations

1. The road layer has no date, surface type or legal status, and `RTE_TYP` / `FOR_TYP` are codes without a legend. Mapped access is therefore not proof of usable or lawful access.
2. Towns are reduced to one point, forests are attached at their nearest road point, and roads are cut at the governorate boundary. Criticality near the edges may be overestimated.

---

**Author:** Wissem Bahrouni · Master Artificial Intelligence, Data & Agentics, Université Paris Dauphine
**Data:** `FOR_NA32`, `RTE_NA32`, `ZU_NA32`, `adm_na32` · **Basemap:** © OpenStreetMap contributors
