# -*- coding: utf-8 -*-
"""
aggregate_hazards.py
16,000 paftadan cikarilan geometrik kusurlari (egim, kurp, genislik, kirilma),
OSM dar kavsak ve cikmaz sokaklari, IBB trafik verisini ve 39 ilce koordinatlarini
birlestirerek konsolide Yol Guvenligi Kara Nokta ve Risk Envanterini olusturur.

YOL HIYERARSISI VE GERCEKCI TRAFIK HIZI MODELI:
- Ana Arter / Otoyol: IBB sensor hizlari (50 - 90 km/s) + geometrik kisit
- Toplayici Cadde: Sehir ici cadde hizi (30 - 45 km/s)
- Ara Sokak: Kentsel ara sokak hizi (15 - 28 km/s, yokus/kurp/dar kesite gore dinamik)
- Cikmaz / Dar Bogaz (W <= 3.5m): Manevra ve adim hizi (8 - 15 km/s)
"""
import os, sys, glob, json, math, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import pandas as pd
import pyproj
from scipy.spatial import cKDTree

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROBLEMS_DIR = os.path.join(BASE_DIR, "problems")
DURAK_MASTER = r"C:\Users\GEGA2\Desktop\Durak los\cikti\durak_los_master.csv"
TRAFFIC_CSV = os.path.join(BASE_DIR, "traffic_geohash.csv")
OSM_INTS = os.path.join(BASE_DIR, "osm_intersections.jsonl")
OSM_DEADS = os.path.join(BASE_DIR, "osm_deadends.jsonl")


def parse_tile_problems(fpath):
    """Tek bir paftanin jsonl dosyasini okur ve muhendislik esiklerine gore suzer."""
    filtered = []
    try:
        with open(fpath, "r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                r = json.loads(line)
                k = r.get("kind")
                val = float(r.get("val", 0.0))
                
                # Muhendislik esik filtreleri
                keep = False
                if k == "EGIM" and val >= 8.0:
                    keep = True
                elif k == "EGIM_KIRILMA" and val >= 6.0:
                    keep = True
                elif k == "KURP" and 0.5 < val <= 75.0:
                    keep = True
                elif k == "GENISLIK" and 0.8 < val <= 5.5:
                    keep = True
                elif k == "DONUS_CEBI":
                    keep = True
                
                if keep:
                    filtered.append({
                        "kind": k,
                        "x": round(float(r["x"]), 2),
                        "y": round(float(r["y"]), 2),
                        "z": round(float(r.get("z", 0.0)), 2),
                        "val": round(val, 2),
                        "name": r.get("name") or "",
                        "tile": r.get("tile") or "",
                        "level": r.get("extra", {}).get("level", "")
                    })
    except Exception:
        pass
    return filtered


def cluster_hazards(records, radius=30.0):
    """Ayni paftada veya bitisik ayni tur kusurlari kumeleyerek tekil tehlike bolgesi yapar."""
    if not records:
        return []
    
    by_kind = {}
    for r in records:
        by_kind.setdefault(r["kind"], []).append(r)
    
    clustered = []
    for k, pts in by_kind.items():
        if len(pts) == 1:
            p = pts[0]
            p["sample_count"] = 1
            p["max_val"] = p["val"]
            p["min_val"] = p["val"]
            clustered.append(p)
            continue
        
        coords = np.array([[p["x"], p["y"]] for p in pts])
        tree = cKDTree(coords)
        visited = set()
        
        for i in range(len(pts)):
            if i in visited:
                continue
            idxs = tree.query_ball_point(coords[i], radius)
            group = [pts[idx] for idx in idxs if idx not in visited]
            for idx in idxs:
                visited.add(idx)
            
            if not group:
                continue
            
            vals = [g["val"] for g in group]
            xs = [g["x"] for g in group]
            ys = [g["y"] for g in group]
            zs = [g["z"] for g in group]
            names = [g["name"] for g in group if g["name"]]
            
            if k in ("KURP", "GENISLIK"):
                rep_val = min(vals)
            else:
                rep_val = max(vals)
            
            clustered.append({
                "kind": k,
                "x": round(float(np.mean(xs)), 2),
                "y": round(float(np.mean(ys)), 2),
                "z": round(float(np.mean(zs)), 2),
                "val": round(rep_val, 2),
                "min_val": round(min(vals), 2),
                "max_val": round(max(vals), 2),
                "sample_count": len(group),
                "name": names[0] if names else "",
                "tile": group[0]["tile"],
                "level": group[0]["level"]
            })
            
    return clustered


def main():
    t0 = time.time()
    print("1. Ilce ve Trafik referans verileri yukleniyor...", flush=True)
    
    # 1. Ilce Referansi
    df_durak = pd.read_csv(DURAK_MASTER)
    EXCLUDE = {"Darıca", "Çayırova", "Gebze"}
    df_durak = df_durak[~df_durak["ilce"].isin(EXCLUDE)].copy()
    durak_coords = np.c_[df_durak["x"].values, df_durak["y"].values]
    durak_ilce = df_durak["ilce"].values
    durak_mahalle = df_durak["mahalle"].fillna("").values
    durak_tree = cKDTree(durak_coords)
    print(f"   -> {len(durak_coords)} durak noktasi ile ilce mekansal KD-Tree kuruldu.")
    
    # 2. Trafik Referansi
    df_traf = pd.read_csv(TRAFFIC_CSV)
    tr = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:5254", always_xy=True)
    tx, ty = tr.transform(df_traf["lon"].values, df_traf["lat"].values)
    traffic_coords = np.c_[tx, ty]
    traffic_tree = cKDTree(traffic_coords)
    traffic_speeds = df_traf["median_speed"].values
    traffic_means = df_traf["mean_speed"].values
    traffic_vehs = df_traf["veh_per_obs"].values
    print(f"   -> {len(traffic_coords)} IBB trafik geohash sensoru TM30 formatina donusturuldu.")
    
    # 3. 15,500+ Paftanin Geometri Problemlerini Oku ve Suz
    print("2. 15,500+ paftadaki 4.88M geometrik kusur taranip suzuluyor...", flush=True)
    flist = sorted(glob.glob(os.path.join(PROBLEMS_DIR, "*.jsonl")))
    
    all_filtered = []
    with ProcessPoolExecutor(max_workers=8) as ex:
        for i, res in enumerate(ex.map(parse_tile_problems, flist, chunksize=100)):
            if res:
                all_filtered.extend(res)
            if (i + 1) % 2500 == 0 or (i + 1) == len(flist):
                print(f"   [{i+1}/{len(flist)}] islendi, toplanan kritik kusur sayisi: {len(all_filtered):,}", flush=True)
                
    print(f"   -> Suzulen kritik kusur sayisi: {len(all_filtered):,} (Gecen sure: {time.time()-t0:.1f}s)")
    
    # 4. Mekansal Kumelenme (Clustering)
    print("3. Bitisik ve ardisik kusurlar kumeleme algoritmasiyla birlestiriliyor...", flush=True)
    t_cl = time.time()
    clustered_hazards = cluster_hazards(all_filtered, radius=30.0)
    print(f"   -> Kumelenmis tekil geometrik tehlike bolgesi: {len(clustered_hazards):,} (Sure: {time.time()-t_cl:.1f}s)")
    
    # 5. OSM Dar Kavsaklar ve Cikmaz Sokaklari Ekle
    print("4. OSM Dar Kavsak ve Cikmaz Sokaklar entegre ediliyor...", flush=True)
    osm_recs = []
    if os.path.exists(OSM_INTS):
        with open(OSM_INTS, "r", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                ang = float(r.get("angle_deg", 90.0))
                if ang <= 45.0:
                    osm_recs.append({
                        "kind": "KAVSAK_ACISI",
                        "x": round(float(r["x"]), 2),
                        "y": round(float(r["y"]), 2),
                        "z": 0.0,
                        "val": round(ang, 1),
                        "min_val": round(ang, 1),
                        "max_val": round(ang, 1),
                        "sample_count": 1,
                        "name": r.get("name") or "",
                        "tile": "",
                        "level": r.get("highway") or ""
                    })
    print(f"   -> Dahil edilen kritik dar acili kavsak (<=45 deg): {len(osm_recs):,}")
    
    osm_dead_recs = []
    if os.path.exists(OSM_DEADS):
        with open(OSM_DEADS, "r", encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                hw = r.get("highway", "")
                if hw in ("primary", "secondary", "tertiary", "residential", "living_street"):
                    osm_dead_recs.append({
                        "kind": "CIKMAZ_SOKAK",
                        "x": round(float(r["x"]), 2),
                        "y": round(float(r["y"]), 2),
                        "z": 0.0,
                        "val": 1.0,
                        "min_val": 1.0,
                        "max_val": 1.0,
                        "sample_count": 1,
                        "name": r.get("name") or "",
                        "tile": "",
                        "level": hw
                    })
    print(f"   -> Dahil edilen onemli cikmaz sokak noktasi: {len(osm_dead_recs):,}")
    
    full_list = clustered_hazards + osm_recs + osm_dead_recs
    df_haz = pd.DataFrame(full_list)
    
    # 6. Ilce & Trafik Sensor Fuzon
    print("5. Ilce ve Trafik sensor eslestirmesi yapiliyor...", flush=True)
    pts = np.c_[df_haz["x"].values, df_haz["y"].values]
    
    d_durak, idx_durak = durak_tree.query(pts)
    df_haz["ilce"] = durak_ilce[idx_durak]
    df_haz["mahalle"] = durak_mahalle[idx_durak]
    df_haz["durak_mesafe_m"] = np.round(d_durak, 1)
    
    d_traf, idx_traf = traffic_tree.query(pts)
    df_haz["trafik_mesafe_m"] = np.round(d_traf, 1)
    df_haz["sensor_hiz_kmh"] = np.round(traffic_speeds[idx_traf], 1)
    df_haz["sensor_ort_hiz_kmh"] = np.round(traffic_means[idx_traf], 1)
    df_haz["arac_yogunlugu"] = np.round(traffic_vehs[idx_traf], 1)

    # 7. YOL HIYERARSISI BELIRLEME (Ana Arter vs Toplayici Cadde vs Ara Sokak vs Cikmaz)
    print("6. Yol hiyerarsisi ve gercekci isletme hizi modeli uygulaniyor...", flush=True)
    
    def determine_road_hierarchy(row):
        name = str(row.get("name") or "").lower()
        level = str(row.get("level") or "").lower()
        kind = row.get("kind")
        val = float(row.get("val", 0.0))
        
        # 1. Ana Arter / Otoyol / Ekspresyol
        arter_keywords = ["bulvar", "otoyol", "çevreyolu", "d-100", "tem", "e-5", "e-80", "o-1", "o-2", "o-3", "o-4", "o-7", "devlet yolu", "bağlantı", "viyadük", "köprü"]
        if any(k in name for k in arter_keywords):
            return "Ana Arter"
        if level in ["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"]:
            return "Ana Arter"
        if level in ["yol_kop_viyaduk", "yol_ust_gecit_acik", "yol_alt_gecit"]:
            return "Ana Arter"
            
        # 2. Toplayici Cadde
        cadde_keywords = ["caddesi", "cadde", "cad."]
        if any(k in name for k in cadde_keywords) and not any(k in name for k in ["sokak", "sokağı"]):
            return "Toplayıcı Cadde"
        if level in ["secondary", "secondary_link", "tertiary", "tertiary_link"]:
            return "Toplayıcı Cadde"
            
        # 3. Cikmaz / Site Ici / Kritik Dar Bogaz
        if kind == "GENISLIK" and val <= 3.5:
            return "Kritik Dar Boğaz / Çıkmaz"
        if kind in ("CIKMAZ_SOKAK", "DONUS_CEBI") or level in ["living_street", "service", "pedestrian"]:
            return "Kritik Dar Boğaz / Çıkmaz"
            
        # 4. Ara Sokak / Mahalle Ici
        return "Ara Sokak"

    df_haz["yol_hiyerarsisi"] = df_haz.apply(determine_road_hierarchy, axis=1)

    # 8. GERCEKCI ISLETME HIZI HESAPLAMA
    def compute_realistic_speed(row):
        hiyerarsi = row["yol_hiyerarsisi"]
        d_traf = row["trafik_mesafe_m"]
        sensor_speed = row["sensor_hiz_kmh"]
        k = row["kind"]
        val = row["val"]
        
        # A) Ana Arter (Hiz Limiti: 70-110 km/s)
        if hiyerarsi == "Ana Arter":
            if d_traf <= 150.0:
                base_speed = sensor_speed
            else:
                base_speed = 65.0 # Tipik arter hizi
            # Viraj veya dik rampada fiziksel kisit
            if k == "KURP" and val <= 50.0:
                base_speed = min(base_speed, max(28.0, val * 0.95))
            elif k == "EGIM" and val >= 10.0:
                base_speed = min(base_speed, 48.0)
            return round(float(base_speed), 1)
            
        # B) Toplayici Cadde (Hiz Limiti: 50 km/s)
        elif hiyerarsi == "Toplayıcı Cadde":
            if d_traf <= 60.0 and sensor_speed <= 55.0:
                base_speed = sensor_speed
            else:
                base_speed = 38.0 # Tipik sehir ici cadde hizi
            if k == "KURP" and val <= 35.0:
                base_speed = min(base_speed, 26.0)
            elif k == "EGIM" and val >= 10.0:
                base_speed = min(base_speed, 30.0)
            elif k == "GENISLIK" and val <= 6.0:
                base_speed = min(base_speed, 30.0)
            return round(float(base_speed), 1)
            
        # C) Ara Sokak (Hiz Limiti: 30 km/s)
        elif hiyerarsi == "Ara Sokak":
            # IBB otoyol sensor hizi KESINLIKLE verilmez!
            base_speed = 25.0 # Standart serbest akis hizi
            if k == "EGIM":
                if val >= 16.0:
                    base_speed = 14.0 # Asiri dik yokus
                elif val >= 12.0:
                    base_speed = 18.0
                elif val >= 8.0:
                    base_speed = 22.0
            elif k == "KURP":
                if val <= 20.0:
                    base_speed = 15.0 # Keskin sokak kosesi
                elif val <= 40.0:
                    base_speed = 18.0
                else:
                    base_speed = 22.0
            elif k == "GENISLIK":
                if val <= 4.5:
                    base_speed = 16.0 # Parklanmali dar sokak
                else:
                    base_speed = 22.0
            elif k == "KAVSAK_ACISI":
                base_speed = 20.0
            return round(float(base_speed), 1)
            
        # D) Kritik Dar Bogaz / Cikmaz / Site Ici (Hiz Limiti: 20 km/s)
        else:
            if k == "GENISLIK" and val <= 3.2:
                base_speed = 10.0 # Tek arac zor geciyor
            elif k in ("CIKMAZ_SOKAK", "DONUS_CEBI"):
                base_speed = 12.0
            else:
                base_speed = 15.0
            return round(float(base_speed), 1)

    df_haz["medyan_hiz_kmh"] = df_haz.apply(compute_realistic_speed, axis=1)

    # 9. YOL GUVENLIGI RISK SKORU (YGE 0-100) - YENIDEN FORMULE EDILMIS MODEL
    # - Ana Arterde: Hiz x Geometri (Yuksek hizda savrulma, devrilme, agir carpisma)
    # - Ara Sokakta: Erisim Engeli x Asiri Egitim Kayma x Itfaiye/Ambulans Kilitlenmesi
    print("7. Revize risk skorlari hesaplaniyor...", flush=True)
    
    def compute_risk_v2(row):
        score = 0.0
        k = row["kind"]
        val = row["val"]
        speed = row["medyan_hiz_kmh"]
        veh = row["arac_yogunlugu"]
        hiyerarsi = row["yol_hiyerarsisi"]
        
        # 1. EGIM (Boyuna Asiri Egitim)
        if k == "EGIM":
            if val >= 18.0:
                score += 65  # Kar ve buzlanmada durulmasi imkansiz rampa
            elif val >= 14.0:
                score += 52
            elif val >= 10.0:
                score += 38
            else:
                score += 25
            # Eger ana arterdeyse yuksek hizda fren mesafesi uzamasi
            if hiyerarsi == "Ana Arter" and speed > 50:
                score += 20
            # Eger ara sokaktaysa itfaiye/cop kamyonu ve yayalar icin kayma riski
            if hiyerarsi == "Ara Sokak" and val >= 14.0:
                score += 15
                
        # 2. EGIM_KIRILMA (Dusey Kurp Yetersizligi / Alt Vurma / Kor Tepe)
        elif k == "EGIM_KIRILMA":
            if val >= 12.0:
                score += 55
            elif val >= 8.0:
                score += 40
            else:
                score += 26
            if hiyerarsi in ("Ana Arter", "Toplayıcı Cadde") and speed > 40:
                score += 22  # Havalanma, alt vurma ve durus gorus mesafesi kaybi
                
        # 3. KURP (Yatay Keskin Viraj)
        elif k == "KURP":
            if val <= 15.0:
                score += 62  # Asiri dar sac tokasi viraji
            elif val <= 30.0:
                score += 48
            elif val <= 50.0:
                score += 35
            else:
                score += 22
            # Ana arterde keskin viraj en buyuk devrilme sebebidir
            if hiyerarsi == "Ana Arter":
                if speed > 50:
                    score += 25
                elif speed > 35:
                    score += 15
            elif hiyerarsi == "Toplayıcı Cadde" and speed > 30:
                score += 15
            elif hiyerarsi == "Ara Sokak" and val <= 15.0:
                score += 10 # Kamyon veya buyuk arac donemez
                
        # 4. GENISLIK (Dar Kesit / Sise Boynu)
        elif k == "GENISLIK":
            if val <= 3.2:
                score += 65  # Itfaiye / ambulans GECEMEZ
            elif val <= 4.0:
                score += 48
            elif val <= 5.0:
                score += 32
            else:
                score += 20
            # Eger toplayici cadde veya ana arterde daralma varsa trafik kilitlenir
            if hiyerarsi in ("Ana Arter", "Toplayıcı Cadde"):
                score += 20
            # Ara sokakta sokak parklanmasiyla tam kilitlenme
            if hiyerarsi == "Ara Sokak" and val <= 3.5:
                score += 18
                
        # 5. KAVSAK_ACISI (Dar Acili Kor Kavsak)
        elif k == "KAVSAK_ACISI":
            if val <= 25.0:
                score += 56  # Kor nokta
            elif val <= 35.0:
                score += 42
            else:
                score += 28
            if hiyerarsi in ("Ana Arter", "Toplayıcı Cadde"):
                score += 20  # Hizli trafige dar acili katilim
            elif hiyerarsi == "Ara Sokak" and val <= 25.0:
                score += 12
                
        # 6. CIKMAZ_SOKAK & DONUS CEBI
        elif k == "CIKMAZ_SOKAK":
            score += 35
            if hiyerarsi in ("Ana Arter", "Toplayıcı Cadde"):
                score += 35  # Beklenmedik cikmaz arter
            else:
                score += 15
                
        elif k == "DONUS_CEBI":
            score += 25
            
        return round(min(100.0, score), 1)

    df_haz["risk_skoru"] = df_haz.apply(compute_risk_v2, axis=1)

    def classify_risk(s):
        if s >= 75.0:
            return "Kritik Kara Nokta"
        elif s >= 55.0:
            return "Yuksek Risk"
        elif s >= 35.0:
            return "Orta Risk"
        else:
            return "Dusuk Risk"
            
    df_haz["risk_seviyesi"] = df_haz["risk_skoru"].apply(classify_risk)

    # 10. Sonuclari Kaydet
    print("8. Sonuclar kaydediliyor...", flush=True)
    out_all_csv = os.path.join(BASE_DIR, "Istanbul_Yol_Guvenligi_Tum_Kusurlar.csv")
    df_haz.to_csv(out_all_csv, index=False, encoding="utf-8-sig")
    print(f"   -> Tum kusurlar: {out_all_csv} ({len(df_haz):,} kayit)")
    
    df_blackspots = df_haz[df_haz["risk_seviyesi"].isin(["Kritik Kara Nokta", "Yuksek Risk"])].copy()
    df_blackspots.sort_values(by="risk_skoru", ascending=False, inplace=True)
    out_bs_csv = os.path.join(BASE_DIR, "Istanbul_Kara_Noktalar_Oncelikli.csv")
    df_blackspots.to_csv(out_bs_csv, index=False, encoding="utf-8-sig")
    print(f"   -> Oncelikli Kara Noktalar: {out_bs_csv} ({len(df_blackspots):,} kayit)")
    
    # Ilce Bazli Ozet Tablo
    ilce_summary = df_haz.groupby("ilce").agg(
        toplam_kusur=("kind", "count"),
        kritik_kara_nokta=("risk_seviyesi", lambda s: (s == "Kritik Kara Nokta").sum()),
        yuksek_risk=("risk_seviyesi", lambda s: (s == "Yuksek Risk").sum()),
        orta_risk=("risk_seviyesi", lambda s: (s == "Orta Risk").sum()),
        dusuk_risk=("risk_seviyesi", lambda s: (s == "Dusuk Risk").sum()),
        ana_arter_kusur=("yol_hiyerarsisi", lambda s: (s == "Ana Arter").sum()),
        cadde_kusur=("yol_hiyerarsisi", lambda s: (s == "Toplayıcı Cadde").sum()),
        ara_sokak_kusur=("yol_hiyerarsisi", lambda s: (s.isin(["Ara Sokak", "Kritik Dar Boğaz / Çıkmaz"])).sum()),
        egim_kusuru=("kind", lambda s: (s == "EGIM").sum()),
        kurp_kusuru=("kind", lambda s: (s == "KURP").sum()),
        dar_bogaz=("kind", lambda s: (s == "GENISLIK").sum()),
        egim_kirilma=("kind", lambda s: (s == "EGIM_KIRILMA").sum()),
        dar_kavsak=("kind", lambda s: (s == "KAVSAK_ACISI").sum()),
        cikmaz_sokak=("kind", lambda s: (s == "CIKMAZ_SOKAK").sum()),
        ortalama_hiz=("medyan_hiz_kmh", "mean"),
        ortalama_risk=("risk_skoru", "mean"),
        maksimum_risk=("risk_skoru", "max")
    ).reset_index()
    
    ilce_summary["ortalama_risk"] = ilce_summary["ortalama_risk"].round(1)
    ilce_summary["ortalama_hiz"] = ilce_summary["ortalama_hiz"].round(1)
    ilce_summary.sort_values(by="kritik_kara_nokta", ascending=False, inplace=True)
    out_ilce_csv = os.path.join(BASE_DIR, "Ilce_Bazli_Yol_Guvenligi_Ozeti.csv")
    ilce_summary.to_csv(out_ilce_csv, index=False, encoding="utf-8-sig")
    print(f"   -> Ilce Ozeti: {out_ilce_csv}")
    
    print("\n================= YOL HIYERARSISI VE HIZ KONTROLU =================")
    print("Yol Hiyerarsisi Dagilimi:")
    print(df_haz["yol_hiyerarsisi"].value_counts())
    print("\nYol Hiyerarsisine Gore Isletme Hizi Dagilimi (km/s):")
    print(df_haz.groupby("yol_hiyerarsisi")["medyan_hiz_kmh"].describe()[["mean", "min", "50%", "max"]])
    print(f"\nToplam calisma suresi: {time.time()-t0:.1f} saniye.")


if __name__ == "__main__":
    main()
