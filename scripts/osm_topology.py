# -*- coding: utf-8 -*-
"""OSM topolojisinden kavsak acisi ve cikmaz sokak noktalari."""
import json, math, collections, time
import numpy as np
import pyproj

tr = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:5254", always_xy=True)

def ll2tm(lon, lat):
    return tr.transform(lon, lat)

RND = 6
def key(c):
    return (round(c[0], RND), round(c[1], RND))

t0 = time.time()
ways = []
with open("work/osm_roads_istanbul.jsonl", encoding="utf-8") as fh:
    for line in fh:
        r = json.loads(line)
        ways.append(r)
print("loaded ways", len(ways), "t", round(time.time()-t0,1), flush=True)

ep_count = collections.Counter()
ep_ways = collections.defaultdict(list)
for wi, w in enumerate(ways):
    cs = w["coords"]
    if len(cs) < 2:
        continue
    k0 = key(cs[0]); kn = key(cs[-1])
    ep_count[k0] += 1
    ep_count[kn] += 1
    ep_ways[k0].append((wi, True))
    ep_ways[kn].append((wi, False))

interior = set()
for w in ways:
    cs = w["coords"]
    for c in cs[1:-1]:
        interior.add(key(c))

dead = []
for k, cnt in ep_count.items():
    if cnt == 1 and k not in interior:
        wi, is_start = ep_ways[k][0]
        w = ways[wi]
        cs = w["coords"]
        pt = cs[0] if is_start else cs[-1]
        lon, lat = pt
        x, y = ll2tm(lon, lat)
        dead.append({"kind": "CIKMAZ_SOKAK", "x": x, "y": y,
                     "lon": lon, "lat": lat, "name": w.get("name"),
                     "highway": w.get("highway"), "osm_id": w.get("osm_id")})

# directions in degree space (conformal -> angles preserved)
node_dirs = collections.defaultdict(list)
for wi, w in enumerate(ways):
    cs = w["coords"]
    if len(cs) < 2:
        continue
    k0 = key(cs[0])
    if ep_count.get(k0, 0) >= 2:
        lon0, lat0 = cs[0]; lon1, lat1 = cs[1]
        node_dirs[k0].append((lon1 - lon0, lat1 - lat0, wi))
    kn = key(cs[-1])
    if ep_count.get(kn, 0) >= 2:
        lonp, latp = cs[-2]; lonn, latn = cs[-1]
        node_dirs[kn].append((lonp - lonn, latp - latn, wi))

key2exact = {}
for w in ways:
    for c in (w["coords"][0], w["coords"][-1]):
        kk = key(c)
        if kk not in key2exact:
            key2exact[kk] = c

int_pts = []
for k, dirs in node_dirs.items():
    uniq = {}
    for dx, dy, wi in dirs:
        if wi in uniq:
            continue
        uniq[wi] = (dx, dy)
    if len(uniq) < 2:
        continue
    vecs = list(uniq.values())
    angs = []
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            a = vecs[i]; b = vecs[j]
            na = math.hypot(a[0], a[1]); nb = math.hypot(b[0], b[1])
            if na < 1e-9 or nb < 1e-9:
                continue
            cos = (a[0] * b[0] + a[1] * b[1]) / (na * nb)
            cos = max(-1.0, min(1.0, cos))
            ang = math.degrees(math.acos(abs(cos)))
            acute = min(ang, 180 - ang)
            angs.append(acute)
    if not angs:
        continue
    minang = min(angs)
    if minang < 70.0:
        c = key2exact.get(k)
        if c is None:
            continue
        x, y = ll2tm(c[0], c[1])
        names = [ways[wi].get("name") for wi in uniq.keys() if ways[wi].get("name")]
        name = names[0] if names else None
        hws = [ways[wi].get("highway") for wi in uniq.keys()]
        int_pts.append({"kind": "KAVSAK_ACISI", "x": x, "y": y,
                        "lon": c[0], "lat": c[1], "name": name,
                        "highway": hws[0], "angle_deg": round(minang, 1),
                        "n_roads": len(uniq)})

with open("work/osm_deadends.jsonl", "w", encoding="utf-8") as fh:
    for r in dead:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
with open("work/osm_intersections.jsonl", "w", encoding="utf-8") as fh:
    for r in int_pts:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")

from collections import Counter
print("deadends", len(dead), flush=True)
print("sharp intersections", len(int_pts), flush=True)
print("dead hw", Counter(d["highway"] for d in dead), flush=True)
print("int hw", Counter(d["highway"] for d in int_pts), flush=True)
print("elapsed", round(time.time() - t0, 1), flush=True)
