# -*- coding: utf-8 -*-
"""IBB trafik verisini akis halinde okuyup geohash bazinda ozetler."""
import json, re, collections, statistics, csv, time, sys

SRC = "ibb_trafik_verisi.json"
pat = re.compile(r'"(\w+)":\s*"([^"]*)"')

def main():
    t = time.time()
    agg = collections.defaultdict(lambda: {"lat": 0.0, "lon": 0.0, "n": 0,
                                           "vsum": 0.0, "vspeeds": [], "veh": 0})
    dates = collections.Counter()
    cur = {}
    nrec = 0
    with open(SRC, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            s = line.strip()
            if s.startswith("{") or s.startswith("},") or s in ("{", "},"):
                if cur:
                    _flush(cur, agg, dates)
                    nrec += 1
                cur = {}
                m = pat.findall(s)
                if m:
                    for k, v in m:
                        cur[k] = v
            elif s.startswith('"'):
                m = pat.findall(s)
                for k, v in m:
                    cur[k] = v
    if cur:
        _flush(cur, agg, dates); nrec += 1
    print("records", nrec, "geohash", len(agg), "dates", len(dates))
    print("date range", min(dates), max(dates))
    with open("work/traffic_geohash.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["geohash", "lat", "lon", "n_obs", "mean_speed", "p10_speed",
                    "median_speed", "veh_total", "veh_per_obs"])
        for gh, a in agg.items():
            v = a["vspeeds"]
            if not v:
                continue
            v.sort()
            p10 = v[int(0.1 * (len(v) - 1))]
            w.writerow([gh, round(a["lat"] / a["n"], 7), round(a["lon"] / a["n"], 7),
                        a["n"], round(a["vsum"] / a["n"], 2), p10,
                        round(statistics.median(v), 2), a["veh"],
                        round(a["veh"] / a["n"], 2)])
    print("elapsed", round(time.time() - t, 1), "s")


def _flush(cur, agg, dates):
    gh = cur.get("GEOHASH")
    if not gh:
        return
    try:
        lat = float(cur["LATITUDE"]); lon = float(cur["LONGITUDE"])
        avg = float(cur["AVERAGE_SPEED"]); veh = int(float(cur["NUMBER_OF_VEHICLES"]))
    except (KeyError, ValueError):
        return
    a = agg[gh]
    a["lat"] += lat; a["lon"] += lon; a["n"] += 1
    a["vsum"] += avg; a["vspeeds"].append(avg); a["veh"] += veh
    d = cur.get("DATE_TIME", "")[:10]
    if d:
        dates[d] += 1


if __name__ == "__main__":
    main()
