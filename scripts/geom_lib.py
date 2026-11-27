# -*- coding: utf-8 -*-
"""Pafta bazli geometrik sorun cikarimi (DGN v8).

Cikti: work/problems/pXXXX.jsonl  (her satir bir sorun adayi)
       work/tilestats.csv         (pafta ozetleri)

Yontem:
  - Yol kenar cizgileri (Yol_* katmanlari, 3B) 5 m araliklarla yeniden orneklenir
  - Boyuna egim g = dZ/ds, egim kirilma farki D = |g(i+1)-g(i)| (10 m)
  - Yatay kurp yaricapi: 10 m aralikli noktalarda donme acisindan R = ds/dtheta
  - Enkesit: her ornekte normal dogrultusunda karsi kenar mesafesi (KD-tree)
  - Donus cebi: kapali kucuk halka yaricapi
"""
import os, sys, glob, json, math, time
import numpy as np

ROAD_LEVELS = ("Yol_Sose", "Yol_Toprak_Duz", "Yol_Toprak_Kesik", "Yol_Stabilize",
               "Yol_Banket", "Yol_Patika", "Yol_Alt_Gecit", "Yol_Ust_Gecit_Acik",
               "Yol_Ust_Gecit_Kapali", "Yol_Kop_Viyaduk", "Yol_Kopru_Viyaduk_Insa",
               "Yol_Tunel", "Yol_Insaat", "Yol_Bisiklet")
CURB = "Yol_Kaldirim_kenari_bordurtasi"

MIN_LEN = 8.0          # m, daha kisa cizgiler atilir
STEP_SLOPE = 5.0
STEP_CURVE = 10.0
STEP_WIDTH = 10.0
R_SCAN = 250.0         # bu yaricapin ustundeki kurplar sorun sayilmaz (on eleme)
G_SCAN = 4.0           # % on eleme
W_SCAN = 16.0          # m on eleme (genis yollar elenir)


def resample(a, step):
    """a: Nx3 -> (M x 3, s) veya None"""
    if len(a) < 2:
        return None
    d = np.r_[0.0, np.cumsum(np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1])))]
    L = float(d[-1])
    if L < MIN_LEN or not np.isfinite(L):
        return None
    s = np.arange(0.0, L, step)
    if len(s) < 3:
        return None
    x = np.interp(s, d, a[:, 0]); y = np.interp(s, d, a[:, 1]); z = np.interp(s, d, a[:, 2])
    return np.c_[x, y, z], s


def median3(v):
    if len(v) < 3:
        return v
    out = v.copy()
    out[1:-1] = np.median(np.vstack([v[:-2], v[1:-1], v[2:]]), axis=0)
    return out


def runs(mask):
    """True ardisik bloklarin (start, end_exclusive) listesi."""
    if not mask.any():
        return []
    m = np.r_[False, mask, False].astype(np.int8)
    dm = np.diff(m)
    starts = np.where(dm == 1)[0]
    ends = np.where(dm == -1)[0]
    return list(zip(starts, ends))


def analyse_road_line(a, lname, out, road_id, xs, ys, zs):
    """Tek yol kenar cizgisi -> egim + kurp + genislik adaylari."""
    # --- boyuna egim ---
    r = resample(a, STEP_SLOPE)
    if r is not None:
        P, s = r
        z = median3(P[:, 2])
        if np.ptp(z) > 0.05:
            g = np.gradient(z, s) * 100.0
            g = median3(g)
            bad = np.abs(g) >= G_SCAN
            for i0, i1 in runs(bad):
                if i1 - i0 < 3:          # en az 10 m sursun
                    continue
                k = i0 + int(np.argmax(np.abs(g[i0:i1])))
                out.append(dict(kind="EGIM", x=float(P[k, 0]), y=float(P[k, 1]),
                                z=float(P[k, 2]), val=float(abs(g[k])),
                                extra=dict(level=lname, uzunluk=round(float(s[i1 - 1] - s[i0]), 1),
                                           isaret="+" if g[k] > 0 else "-")))
            # dusey kirilma
            if len(g) > 2:
                D = np.abs(np.diff(g))
                bad2 = D >= 4.0
                for i0, i1 in runs(bad2):
                    k = i0 + int(np.argmax(D[i0:i1]))
                    out.append(dict(kind="EGIM_KIRILMA", x=float(P[k, 0]), y=float(P[k, 1]),
                                    z=float(P[k, 2]), val=float(D[k]),
                                    extra=dict(level=lname)))
    # --- yatay kurp ---
    r = resample(a, STEP_CURVE)
    if r is None:
        return
    P, s = r
    if len(P) < 5:
        return
    v1 = P[1:-1, :2] - P[:-2, :2]
    v2 = P[2:, :2] - P[1:-1, :2]
    n1 = np.hypot(v1[:, 0], v1[:, 1]); n2 = np.hypot(v2[:, 0], v2[:, 1])
    ok = (n1 > 1e-6) & (n2 > 1e-6)
    dth = np.zeros(len(v1))
    cross = v1[:, 0] * v2[:, 1] - v1[:, 1] * v2[:, 0]
    dot = (v1 * v2).sum(1)
    dth[ok] = np.arctan2(cross[ok], dot[ok])
    ds = 0.5 * (n1 + n2)
    R = np.full(len(dth), 1e9)
    good = ok & (np.abs(dth) > 1e-4)
    R[good] = ds[good] / np.abs(dth[good])
    # 3 ardisik ornek (>=30 m) boyunca kucuk yaricap ara
    bad = R < R_SCAN
    for i0, i1 in runs(bad):
        if i1 - i0 < 3:
            continue
        k = i0 + int(np.argmin(R[i0:i1]))
        Rk = float(R[k])
        if not np.isfinite(Rk):
            continue
        out.append(dict(kind="KURP", x=float(P[k + 1, 0]), y=float(P[k + 1, 1]),
                        z=float(P[k + 1, 2]), val=Rk,
                        extra=dict(level=lname, yon="sol" if dth[k] > 0 else "sag",
                                   yay=round(float(s[min(i1, len(s) - 1)] - s[i0]), 1))))
    # --- genislik ---
    step = int(round(STEP_WIDTH / STEP_CURVE))
    idx = np.arange(0, len(P), step)
    if len(idx) < 2:
        return
    T = np.gradient(P[:, :2], axis=0)
    for k in idx:
        t = T[k]
        nt = math.hypot(t[0], t[1])
        if nt < 1e-6:
            continue
        nx, ny = -t[1] / nt, t[0] / nt
        p = P[k, :2]
        cand = tree.query_ball_point(p, 30.0)
        if not cand:
            continue
        cx = xs[cand]; cy = ys[cand]; cid = zs[cand]
        sel = cid != road_id
        if not sel.any():
            continue
        off = (cx[sel] - p[0]) * nx + (cy[sel] - p[1]) * ny
        pos = off[off > 0.8]
        neg = off[off < -0.8]
        if len(pos) == 0 or len(neg) == 0:
            continue
        wr = float(pos.min()); wl = float(-neg.max())
        W = wr + wl
        if W <= W_SCAN and W > 1.0:
            out.append(dict(kind="GENISLIK", x=float(p[0]), y=float(p[1]),
                            z=float(P[k, 2]), val=W,
                            extra=dict(level=lname, sag=round(wr, 1), sol=round(wl, 1))))


tree = None
def set_tree(t):
    global tree
    tree = t


def one(path, tile_id):
    import ezdgn
    from scipy.spatial import cKDTree
    recs = []
    stats = dict(tile=tile_id, n_road=0, n_curb=0, road_len=0.0,
                 n_kot=0, n_name=0, xmin=0.0, ymin=0.0, xmax=0.0, ymax=0.0, err="")
    try:
        doc = ezdgn.open_document(path)
        lvn = {l.level_id: l.name for l in doc.levels}
        m = doc.models[0]
        lines = []      # (level, arr)
        names = []      # (x, y, text)
        kots = []       # (x, y, z, text)
        for e in m.all_entities:
            n = lvn.get(e.common.level, "")
            d = e.data
            if n in ROAD_LEVELS:
                vs = d.vertices
                if len(vs) >= 2:
                    a = np.array([[p.master[0], p.master[1], p.master[2]] for p in vs], dtype=float)
                    lines.append((n, a))
            elif n == CURB:
                stats["n_curb"] += 1
            elif n == "Y_Cadde_Yol" and d.text and d.origin is not None:
                names.append((d.origin.master[0], d.origin.master[1], d.text.strip()))
            elif n in ("Y_Yol_Kotu", "Y_Kot_Noktasi") and d.text:
                z = d.origin.master[2] if d.origin is not None else np.nan
                if d.origin is not None:
                    kots.append((d.origin.master[0], d.origin.master[1], z, d.text.strip()))
        stats["n_road"] = len(lines)
        stats["n_kot"] = len(kots)
        stats["n_name"] = len(names)
        if not lines:
            return recs, stats
        # bbox & uzunluk
        L = 0.0
        xs = []; ys = []
        for _n, a in lines:
            L += float(np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1])).sum())
            xs += [a[:, 0].min(), a[:, 0].max()]; ys += [a[:, 1].min(), a[:, 1].max()]
        stats["road_len"] = round(L, 1)
        stats["xmin"], stats["xmax"] = round(min(xs), 1), round(max(xs), 1)
        stats["ymin"], stats["ymax"] = round(min(ys), 1), round(max(ys), 1)
        if L < 30:
            return recs, stats
        # genislik icin 1 m aralikli nokta bulutu
        pts = []
        ids = []
        for rid, (_n, a) in enumerate(lines):
            r = resample(a, 1.0)
            if r is None:
                continue
            pts.append(r[0][:, :2]); ids.append(np.full(len(r[0]), rid))
        if pts:
            P = np.vstack(pts); I = np.concatenate(ids)
            set_tree(cKDTree(P))
            for rid, (ln, a) in enumerate(lines):
                b = np.c_[a[:, 0], a[:, 1], a[:, 2]]
                analyse_road_line(b, ln, recs, rid, P[:, 0], P[:, 1], I)
        # donus cebi (kapali kucuk halka)
        for ln, a in lines:
            if np.hypot(a[0, 0] - a[-1, 0], a[0, 1] - a[-1, 1]) < 2.0:
                per = float(np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1])).sum())
                r_est = per / (2 * math.pi)
                if 1.5 < r_est < 7.0:
                    recs.append(dict(kind="DONUS_CEBI", x=float(a[:, 0].mean()),
                                     y=float(a[:, 1].mean()), z=float(a[:, 2].mean()),
                                     val=r_est, extra=dict(level=ln)))
        # isimlendirme icin yakin sokak adlari
        for r in recs:
            best = None; bd = 1e9
            for (nx, ny, tx) in names:
                dd = (nx - r["x"]) ** 2 + (ny - r["y"]) ** 2
                if dd < bd:
                    bd = dd; best = tx
            if best and bd <= 80 ** 2:
                r["name"] = best
        for r in recs:
            r["tile"] = tile_id
    except Exception as ex:
        stats["err"] = str(ex)[:150]
    return recs, stats


if __name__ == "__main__":
    pass
