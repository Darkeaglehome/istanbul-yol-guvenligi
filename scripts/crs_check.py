# -*- coding: utf-8 -*-
"""CRS doğrulama: DGN (TM30 varsayımı) vs OSM pbf yolları."""
import json, glob, os, math
import numpy as np
import pyproj
from shapely.geometry import LineString

# DGN bir pafta oku
import sys
sys.path.insert(0, os.path.dirname(__file__))
import ezdgn  # noqa

DGN = "2017_HALIHAZIR_ALTLIK_dgn/30_3/E20D18B3A.DGN"
doc = ezdgn.open_document(DGN)
lvn = {l.level_id: l.name for l in doc.levels}
ROAD = {"Yol_Sose"}
pts = []
for e in doc.models[0].all_entities:
    n = lvn.get(e.common.level, "")
    if n in ROAD:
        vs = e.data.vertices
        if len(vs) >= 2:
            for p in vs:
                pts.append((p.master[0], p.master[1]))
print("dgn n pts", len(pts))
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
print("dgn bbox", min(xs), min(ys), max(xs), max(ys))

# OSM ways in bbox reproject to TM30
tr = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:5254", always_xy=True)
# bbox in lon/lat approx from dgn bbox via inverse
inv = pyproj.Transformer.from_crs("EPSG:5254", "EPSG:4326", always_xy=True)
minlon, minlat = inv.transform(min(xs), min(ys))
maxlon, maxlat = inv.transform(max(xs), max(ys))
print("lonlat bbox", minlon, minlat, maxlon, maxlat)

osm_pts = []
nways = 0
with open("work/osm_roads_istanbul.jsonl", encoding="utf-8") as fh:
    for line in fh:
        r = json.loads(line)
        cs = r["coords"]
        xs_ = [c[0] for c in cs]; ys_ = [c[1] for c in cs]
        if max(xs_) < minlon or min(xs_) > maxlon or max(ys_) < minlat or min(ys_) > maxlat:
            continue
        nways += 1
        for c in cs:
            x, y = tr.transform(c[0], c[1])
            osm_pts.append((x, y))
print("osm ways in bbox", nways, "pts", len(osm_pts))

# nearest distance from each dgn pt to osm pt set
if osm_pts:
    from scipy.spatial import cKDTree
    tree = cKDTree(np.array(osm_pts))
    d, _ = tree.query(np.array(pts))
    print("nearest dist m: min/median/max", np.min(d), np.median(d), np.max(d))
    print("frac < 10m", (d < 10).mean(), "frac < 25m", (d < 25).mean())
