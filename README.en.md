# Istanbul Road Safety & Geometric Defect Analysis

**Blackspot analysis across Istanbul's 39 districts, built from the 3D road geometry of 15,522 cadastral sheets (1:1000), OpenStreetMap road-network topology and İBB (Istanbul Metropolitan Municipality) traffic sensor data.**

[Türkçe sürüm →](README.md) · [Live map](https://darkeaglehome.github.io/istanbul-yol-guvenligi/) · [Methodology](docs/METODOLOJI_YOL_GUVENLIGI.md)

---

## Overview

This project reads a road network not only through traffic volume but through its **physical geometry**: excessive gradients, tight horizontal curves, narrow cross-sections and bottlenecks, vertical crest/sag breaks, acute-angle blind junctions, and in-network dead ends. Each defect point is weighted by observed speed and vehicle volume to produce a 0–100 **Risk Score**.

| Metric | Value |
| :--- | ---: |
| Districts analysed | **39** |
| Geometric defect points detected | **~1.1 million** (1,100,477) |
| Critical blackspots (risk ≥ 75) | **142,458** |
| High-risk points (risk 55–74) | **587,028** |
| Mean risk score | **59.4 / 100** |
| Points rendered on the interactive map | **34,537** |
| Raw data processed | **~1.4 GB** |

Districts with the most critical blackspots: **Şile (18,668)**, **Beykoz (9,427)**, **Çatalca (8,657)**, **Silivri (8,250)**, **Sarıyer (6,235)**.
Highest mean risk score: **Bakırköy (62.6)**, **Zeytinburnu (62.6)**, **Kadıköy (62.5)**, **Bayrampaşa (61.8)**, **Ataşehir (61.2)**.

---

## Interactive Map

**[darkeaglehome.github.io/istanbul-yol-guvenligi](https://darkeaglehome.github.io/istanbul-yol-guvenligi/)**

A single self-contained HTML file (`index.html`, ~4.4 MB). No build step — open it in a browser.

**Features**

- Colour-coded point layer for 6 defect types, each toggleable
- Risk threshold presets: All / ≥ 55 High / ≥ 75 Critical / ≥ 85 Extreme
- Road hierarchy filter: Arterial / Collector street / Local street
- District focus menu (flies the map to the district centroid)
- Instant search over street, neighbourhood and district names
- Click a point for defect type, measured value, road class, operating speed, district/neighbourhood, cadastral sheet ID and a Google Maps link
- Clickable top-list of the highest-risk blackspots
- Five basemaps: Esri Imagery (Hybrid), Street, Topographic, Dark Gray, Light Gray

**Note:** basemap tiles come from Esri ArcGIS Online and Leaflet from the unpkg CDN, so an internet connection is required.

---

## Data Sources

| Data | Format | Extent |
| :--- | :--- | :--- |
| 1:1000 base maps (halihazır) | DGN v8 (`Yol_Sose`, `Yol_Kaldirim_kenari_bordurtasi`, `Y_Kot_Noktasi`, `Y_Cadde_Yol`) | 15,522 sheets (2017) |
| OSM road network topology | OSM PBF / GeoJSONL (`highway=*`) | ~125 MB, ~88,000 nodes |
| İBB traffic speed & volume | JSON / geohash (`AVERAGE_SPEED`, `NUMBER_OF_VEHICLES`) | 552 MB, 2,400 sensors |
| İETT stop & district reference | CSV (TM30) | 15,941 stops, 39 districts |

---

## Methodology (summary)

Full detail, thresholds and formulas: **[docs/METODOLOJI_YOL_GUVENLIGI.md](docs/METODOLOJI_YOL_GUVENLIGI.md)**

**1. Geometric defect extraction** (`scripts/geom_lib.py`)

- **Longitudinal gradient:** centreline resampled every 5 m, elevation profile smoothed with a 3-tap median filter, `g = (dZ/ds) × 100`. Thresholds: ≥ 8% / ≥ 12% / ≥ 16%.
- **Horizontal curve radius:** from the deflection angle between consecutive tangent vectors, `R = ds / |dθ|`. Thresholds: ≤ 75 m / ≤ 35 m / ≤ 15 m.
- **Clear cross-section width:** normal-direction distance to the opposite kerb/boundary via KD-Tree. Thresholds: ≤ 5.5 m / ≤ 3.5 m.
- **Vertical gradient break:** `Δ = |g(i+1) − g(i)|`, threshold ≥ 6%.
- **Junction angle:** acute angle between vectors meeting at a node, threshold ≤ 45°.
- **Dead ends:** degree-1 nodes in the OSM topology.

**2. Risk score** — AASHTO/KGM-style 0–100:

```
Risk Score = Geometry base score + Speed multiplier + Volume multiplier + Function score
```

Classes: **≥ 75** critical blackspot · **55–74** high risk · **35–54** moderate · **< 35** low.

---

## Repository Layout

```
.
├── index.html                  # Interactive Leaflet map (GitHub Pages entry point)
├── README.md                   # Turkish version
├── README.en.md                # This file
├── data/
│   └── Ilce_Bazli_Yol_Guvenligi_Ozeti.csv   # Consolidated 39-district summary
├── docs/
│   ├── METODOLOJI_YOL_GUVENLIGI.md          # Detailed methodology (Turkish)
│   ├── Istanbul_Geneli_Yol_Guvenligi_ve_Geometrik_Kusurlar_Raporu.docx
│   └── Istanbul_Yol_Guvenligi_ve_Kara_Noktalar_Raporu.xlsx
└── scripts/
    ├── generate_interactive_map.py   # Builds the HTML map
    ├── geom_lib.py                   # Geometry / defect extraction library
    ├── aggregate_hazards.py          # Merges defects and scores risk
    ├── osm_topology.py               # OSM junction / dead-end topology
    ├── osm_extract.py                # Extracts the Istanbul network from PBF
    ├── traffic_agg.py                # Aggregates İBB sensors per geohash
    ├── scan_index.py                 # DGN sheet inventory and tile mapping
    ├── crs_check.py                  # Coordinate reference system checks
    ├── run_geom.py                   # Batch geometry extraction
    ├── generate_charts_and_excel.py  # Charts + Excel workbook
    └── generate_word_report.py       # Word report
```

---

## Deliverables

- **Word report** (`docs/…Geometrik_Kusurlar_Raporu.docx`): 6 chapters, 5 figures, full 39-district table and an action plan.
- **Excel workbook** (`docs/…Kara_Noktalar_Raporu.xlsx`): 7 sheets — executive summary, district distribution, top 1000 critical blackspots, steep roads, sharp curves, bottlenecks, acute junctions.
- **Interactive map** (`index.html`).
- **District summary** (`data/Ilce_Bazli_Yol_Guvenligi_Ozeti.csv`): 17 columns including raw defect counts.

> **Not included in the repo:** raw DGN sheets, the OSM PBF (~650 MB), the İBB traffic JSON (~550 MB) and the full defect tables (`Istanbul_Yol_Guvenligi_Tum_Kusurlar.csv` 187 MB, `Istanbul_Kara_Noktalar_Oncelikli.csv` 127 MB), due to size and licensing. The scripts expect those files beside them.

---

## Running Locally

No setup needed for the map:

```bash
git clone https://github.com/Darkeaglehome/istanbul-yol-guvenligi.git
cd istanbul-yol-guvenligi
# open index.html in a browser, or:
python -m http.server 8000   # http://localhost:8000
```

To regenerate the map (requires the raw data):

```bash
pip install pandas numpy pyproj geopandas shapely scipy openpyxl python-docx matplotlib
python scripts/generate_interactive_map.py
```

> The scripts resolve data paths relative to their own directory (`scripts/`); copy the raw CSVs there or adjust `BASE_DIR` before running.

---

## License & Attribution

Code may be shared under the MIT license. Source datasets remain under their own licenses: İBB Open Data Portal, OpenStreetMap contributors (ODbL) and Esri ArcGIS Online (basemap tiles). The reports and map are analytical outputs for planning/research use and should not replace field verification before engineering decisions.
