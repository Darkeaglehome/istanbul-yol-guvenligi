# -*- coding: utf-8 -*-
"""Tum paftalarda geometri analizini paralel calistirir."""
import os, sys, glob, csv, json, time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = "2017_HALIHAZIR_ALTLIK_dgn/30_3"
OUT = "work/problems"


def task(path):
    import geom_lib
    tile = os.path.basename(path)[:-4]
    recs, stats = geom_lib.one(path, tile)
    return tile, recs, stats


def main():
    os.makedirs(OUT, exist_ok=True)
    files = sorted(glob.glob(os.path.join(ROOT, "*.DGN")))
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(files)
    offset = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    files = files[offset:offset + limit]
    print("tiles:", len(files), flush=True)
    t = time.time()
    stats_rows = []
    nprob = 0
    with open("work/tilestats.csv", "w", newline="", encoding="utf-8") as fh:
        w = None
        with ProcessPoolExecutor(max_workers=5) as ex:
            futs = {ex.submit(task, f): f for f in files}
            for i, fut in enumerate(as_completed(futs)):
                tile, recs, stats = fut.result()
                if recs:
                    with open(os.path.join(OUT, tile + ".jsonl"), "w", encoding="utf-8") as pf:
                        for r in recs:
                            pf.write(json.dumps(r, ensure_ascii=False) + "\n")
                nprob += len(recs)
                stats_rows.append(stats)
                if i % 200 == 0:
                    el = time.time() - t
                    print(f"{i}/{len(files)} {el:.0f}s eta {el/max(i,1)*(len(files)-i):.0f}s "
                          f"problems={nprob}", flush=True)
        keys = list(stats_rows[0].keys())
        wr = csv.DictWriter(fh, fieldnames=keys); wr.writeheader(); wr.writerows(stats_rows)
    print("done", round(time.time() - t, 1), "s, problems:", nprob)


if __name__ == "__main__":
    main()
