# -*- coding: utf-8 -*-
"""Pafta envanteri: her DGN icin bbox, eleman sayilari, yol uzunlugu."""
import os, sys, glob, time, csv
import numpy as np
from concurrent.futures import ProcessPoolExecutor

ROOT = "2017_HALIHAZIR_ALTLIK_dgn/30_3"

ROAD_LEVELS = ("Yol_Sose", "Yol_Toprak_Duz", "Yol_Toprak_Kesik", "Yol_Stabilize",
               "Yol_Banket", "Yol_Patika", "Yol_Alt_Gecit", "Yol_Ust_Gecit_Acik",
               "Yol_Ust_Gecit_Kapali", "Yol_Kop_Viyaduk", "Yol_Kopru_Viyaduk_Insa",
               "Yol_Tunel", "Yol_Insaat", "Yol_Bisiklet")


def one(path):
    import ezdgn
    rec = dict(file=os.path.basename(path), n_ent=0, n_road=0, n_curb=0,
               n_kot=0, n_name=0, n_bld=0, road_len=0.0, xmin=0.0, ymin=0.0,
               xmax=0.0, ymax=0.0, err="")
    try:
        doc = ezdgn.open_document(path)
        lvn = {l.level_id: l.name for l in doc.levels}
        m = doc.models[0]
        xs = []
        ys = []
        road_len = 0.0
        for e in m.all_entities:
            n = lvn.get(e.common.level, "")
            d = e.data
            rec["n_ent"] += 1
            if n in ROAD_LEVELS or n == "Yol_Kaldirim_kenari_bordurtasi":
                vs = d.vertices
                if vs:
                    a = np.array([[p.master[0], p.master[1]] for p in vs], dtype=float)
                    step = np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1])).sum()
                    if n == "Yol_Kaldirim_kenari_bordurtasi":
                        rec["n_curb"] += 1
                    else:
                        rec["n_road"] += 1
                        road_len += step
                    xs.append(a[:, 0].min()); xs.append(a[:, 0].max())
                    ys.append(a[:, 1].min()); ys.append(a[:, 1].max())
            elif n == "Y_Yol_Kotu" or n == "Y_Kot_Noktasi":
                rec["n_kot"] += 1
                if d.origin is not None:
                    xs.append(d.origin.master[0]); ys.append(d.origin.master[1])
            elif n == "Y_Cadde_Yol":
                rec["n_name"] += 1
                if d.origin is not None:
                    xs.append(d.origin.master[0]); ys.append(d.origin.master[1])
            elif n in ("Y_Yapi", "B_Yapi"):
                rec["n_bld"] += 1
        rec["road_len"] = round(road_len, 1)
        if xs:
            rec["xmin"], rec["xmax"] = round(min(xs), 1), round(max(xs), 1)
            rec["ymin"], rec["ymax"] = round(min(ys), 1), round(max(ys), 1)
    except Exception as ex:
        rec["err"] = str(ex)[:120]
    return rec


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "*.DGN")))
    n = int(sys.argv[1]) if len(sys.argv) > 1 else len(files)
    files = files[:n]
    print("tiles:", len(files), flush=True)
    t = time.time()
    rows = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, r in enumerate(ex.map(one, files, chunksize=20)):
            rows.append(r)
            if i % 500 == 0:
                el = time.time() - t
                print(f"{i}/{len(files)}  {el:.0f}s  eta {el/max(i,1)*(len(files)-i):.0f}s", flush=True)
    keys = list(rows[0].keys())
    with open("work/pafta_index.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader(); w.writerows(rows)
    print("done", round(time.time() - t, 1), "s -> work/pafta_index.csv")


if __name__ == "__main__":
    main()
