# -*- coding: utf-8 -*-
"""Turkiye pbf -> Istanbul yol cizgileri (GeoJSONL)."""
import json, sys, time

BBOX = (27.5, 40.55, 30.2, 41.85)  # minlon, minlat, maxlon, maxlat
SKIP = {"footway", "steps", "path", "cycleway", "bridleway", "corridor",
        "elevator", "platform", "construction", "proposed", "raceway"}

import osmium


class RoadHandler(osmium.SimpleHandler):
    def __init__(self, out):
        super().__init__()
        self.out = out
        self.n = 0

    def way(self, w):
        tags = w.tags
        hw = tags.get("highway")
        if hw is None or hw in SKIP:
            return
        try:
            coords = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(coords) < 2:
            return
        xs = [c[0] for c in coords]; ys = [c[1] for c in coords]
        if max(xs) < BBOX[0] or min(xs) > BBOX[2] or max(ys) < BBOX[1] or min(ys) > BBOX[3]:
            return
        rec = {
            "osm_id": w.id,
            "highway": hw,
            "name": tags.get("name"),
            "lanes": tags.get("lanes"),
            "maxspeed": tags.get("maxspeed"),
            "oneway": tags.get("oneway"),
            "surface": tags.get("surface"),
            "junction": tags.get("junction"),
            "bridge": tags.get("bridge"),
            "tunnel": tags.get("tunnel"),
            "coords": [[round(c[0], 7), round(c[1], 7)] for c in coords],
        }
        self.out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self.n += 1


def main():
    t = time.time()
    src = "work/turkey-latest.osm.pbf"
    with open("work/osm_roads_istanbul.jsonl", "w", encoding="utf-8") as fh:
        h = RoadHandler(fh)
        h.apply_file(src, locations=True)
        print("ways:", h.n)
    print("elapsed", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
