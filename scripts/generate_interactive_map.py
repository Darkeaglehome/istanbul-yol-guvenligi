# -*- coding: utf-8 -*-
"""
generate_interactive_map.py
Kullanicinin problem turlerini (Egim, Kurp, Genislik, Kirilma, Kavsak, Cikmaz),
risk seviyelerini ve ilceleri filtreleyebilecegi yuksek performansli,
estetik ve interaktif HTML Leaflet haritasini olusturur.
"""
import os, sys, json, time, shutil
import numpy as np
import pandas as pd
import pyproj

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_BS = os.path.join(BASE_DIR, "Istanbul_Kara_Noktalar_Oncelikli.csv")
CSV_ILCE = os.path.join(BASE_DIR, "Ilce_Bazli_Yol_Guvenligi_Ozeti.csv")

OUT_HTML = os.path.join(BASE_DIR, "Istanbul_Yol_Guvenligi_Interaktif_Harita.html")
DESKTOP_HTML = r"C:\Users\GEGA2\Desktop\Istanbul_Yol_Guvenligi_Interaktif_Harita.html"


def prepare_map_data():
    print("1. Veri seti yukleniyor ve ornekleniyor...", flush=True)
    df = pd.read_csv(CSV_BS, low_memory=False)
    df_ilce = pd.read_csv(CSV_ILCE, low_memory=False)
    
    # Koordinatlari WGS84'e (lat, lon) cevir
    tr_inv = pyproj.Transformer.from_crs("EPSG:5254", "EPSG:4326", always_xy=True)
    
    # Performans ve tarayici optimizasyonu:
    # 35.000 noktayi dengeli (stratified) olarak secelim:
    # Tum Kritik Kara Noktalar oncelikli, ardindan Yuksek risklilerden ilce ve tur bazli temsil
    print(f"   -> Toplam oncelikli veri: {len(df):,} nokta.")
    
    # Kritik Kara Noktalar (Risk >= 75)
    df_kritik = df[df["risk_skoru"] >= 75].copy()
    # Eger 25.000'den fazlaysa en yuksek skorlu 25.000'i al
    if len(df_kritik) > 25000:
        df_kritik = df_kritik.sort_values(by="risk_skoru", ascending=False).head(25000)
        
    # Yuksek risklilerden (55 <= Risk < 75) 10.000 nokta ilce ve tur bazinda dengeli ornekle
    df_yuksek = df[(df["risk_skoru"] >= 55) & (df["risk_skoru"] < 75)].copy()
    if len(df_yuksek) > 10000:
        df_yuksek = df_yuksek.groupby(["ilce", "kind"], group_keys=False).apply(
            lambda x: x.sample(n=min(len(x), max(10, int(10000 * len(x) / len(df_yuksek)))), random_state=42)
        )
        if len(df_yuksek) > 12000:
            df_yuksek = df_yuksek.head(10000)
            
    df_sample = pd.concat([df_kritik, df_yuksek]).drop_duplicates(subset=["x", "y"]).copy()
    print(f"   -> Haritada gosterilecek secilmis nokta sayisi: {len(df_sample):,}")
    
    lons, lats = tr_inv.transform(df_sample["x"].values, df_sample["y"].values)
    df_sample["lat"] = np.round(lats, 6)
    df_sample["lon"] = np.round(lons, 6)
    
    # Gecersiz veya Istanbul disi koordinat filtresi
    valid = (df_sample["lat"] >= 40.7) & (df_sample["lat"] <= 41.6) & (df_sample["lon"] >= 27.9) & (df_sample["lon"] <= 29.9)
    df_sample = df_sample[valid].copy()
    
    # JSON icin kompakt format:
    # [lat, lon, kind_id, val, risk_skoru, speed, veh, name, ilce, mahalle, tile]
    kind_to_id = {
        "EGIM": 1,
        "KURP": 2,
        "GENISLIK": 3,
        "EGIM_KIRILMA": 4,
        "KAVSAK_ACISI": 5,
        "CIKMAZ_SOKAK": 6,
        "DONUS_CEBI": 7
    }
    
    points_compact = []
    for idx, r in df_sample.iterrows():
        kid = kind_to_id.get(r["kind"], 0)
        points_compact.append([
            float(r["lat"]),
            float(r["lon"]),
            int(kid),
            float(round(r["val"], 1)),
            float(round(r["risk_skoru"], 1)),
            float(round(r["medyan_hiz_kmh"], 0)),
            float(round(r["arac_yogunlugu"], 0)),
            str(r["name"]) if pd.notna(r["name"]) and str(r["name"]).strip() else "",
            str(r["ilce"]),
            str(r["mahalle"]) if pd.notna(r["mahalle"]) else "",
            str(r["tile"]),
            str(r.get("yol_hiyerarsisi", "Ara Sokak"))
        ])
        
    # Ilce Merkezleri ve Istatistikleri
    ilce_stats = {}
    for idx, r in df_ilce.iterrows():
        # Ilceye ait noktalarin agirlik merkezi
        pts_ilce = df_sample[df_sample["ilce"] == r["ilce"]]
        if len(pts_ilce) > 0:
            c_lat = float(pts_ilce["lat"].median())
            c_lon = float(pts_ilce["lon"].median())
        else:
            c_lat = 41.0082
            c_lon = 28.9784
        ilce_stats[r["ilce"]] = {
            "toplam": int(r["toplam_kusur"]),
            "kritik": int(r["kritik_kara_nokta"]),
            "yuksek": int(r["yuksek_risk"]),
            "risk": float(r["ortalama_risk"]),
            "lat": round(c_lat, 5),
            "lon": round(c_lon, 5)
        }
        
    return points_compact, ilce_stats


def build_html(points, ilce_stats):
    print("2. HTML harita sablonu olusturuluyor...", flush=True)
    
    points_json = json.dumps(points, ensure_ascii=False)
    ilce_json = json.dumps(ilce_stats, ensure_ascii=False)
    
    html_content = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>İstanbul Yol Güvenliği ve Geometrik Kusurlar İnteraktif Haritası</title>
    
    <!-- Leaflet CSS -->
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <!-- Google Fonts -->
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    
    <style>
        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        html, body {{
            height: 100%;
            width: 100%;
            overflow: hidden;
            background: #1a1d24;
        }}
        #map {{
            height: 100%;
            width: 100%;
            z-index: 1;
        }}
        
        /* Modern Glassmorphism Kontrol Paneli */
        .glass-panel {{
            position: absolute;
            top: 20px;
            left: 20px;
            z-index: 1000;
            width: 380px;
            max-height: calc(100vh - 40px);
            background: rgba(25, 30, 42, 0.88);
            backdrop-filter: blur(14px);
            -webkit-backdrop-filter: blur(14px);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 14px;
            box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
            color: #f1f2f6;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            transition: all 0.3s ease;
        }}
        .panel-header {{
            padding: 16px 20px;
            background: linear-gradient(135deg, #1b365d 0%, #0d213f 100%);
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            border-radius: 14px 14px 0 0;
        }}
        .panel-header h1 {{
            font-size: 15px;
            font-weight: 700;
            color: #ffffff;
            line-height: 1.3;
            letter-spacing: -0.2px;
        }}
        .panel-header p {{
            font-size: 11px;
            color: #9cb3d3;
            margin-top: 4px;
        }}
        .panel-body {{
            padding: 16px 20px;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}
        
        /* KPI Sayaçları */
        .kpi-row {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 10px;
        }}
        .kpi-card {{
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 8px;
            padding: 10px 12px;
            text-align: center;
        }}
        .kpi-val {{
            font-size: 18px;
            font-weight: 700;
            color: #ff4757;
        }}
        .kpi-val.blue {{ color: #2ed573; }}
        .kpi-val.yellow {{ color: #ffa502; }}
        .kpi-label {{
            font-size: 10px;
            color: #a4b0be;
            margin-top: 2px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        
        /* Filtre Başlıkları */
        .filter-section h3 {{
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            color: #747d8c;
            letter-spacing: 0.7px;
            margin-bottom: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .filter-btn-toggle {{
            font-size: 10px;
            color: #70a1ff;
            cursor: pointer;
            text-transform: none;
        }}
        
        /* Problem Türü Checkbox Listesi */
        .problem-toggles {{
            display: flex;
            flex-direction: column;
            gap: 6px;
        }}
        .toggle-item {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.06);
            padding: 7px 10px;
            border-radius: 7px;
            cursor: pointer;
            transition: all 0.2s ease;
            user-select: none;
        }}
        .toggle-item:hover {{
            background: rgba(255, 255, 255, 0.08);
        }}
        .toggle-left {{
            display: flex;
            align-items: center;
            gap: 9px;
            font-size: 12px;
            font-weight: 500;
        }}
        .color-dot {{
            width: 11px;
            height: 11px;
            border-radius: 50%;
            flex-shrink: 0;
            box-shadow: 0 0 8px currentColor;
        }}
        .toggle-badge {{
            font-size: 10.5px;
            font-weight: 600;
            padding: 2px 7px;
            border-radius: 10px;
            background: rgba(255, 255, 255, 0.1);
            color: #ced6e0;
        }}
        .toggle-checkbox {{
            accent-color: #ff4757;
            width: 14px;
            height: 14px;
            cursor: pointer;
        }}
        
        /* İlçe Seçici & Arama */
        .select-input, .text-input {{
            width: 100%;
            background: rgba(0, 0, 0, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.15);
            color: #ffffff;
            padding: 8px 12px;
            border-radius: 7px;
            font-size: 12px;
            outline: none;
            transition: border 0.2s;
        }}
        .select-input:focus, .text-input:focus {{
            border-color: #70a1ff;
        }}
        .select-input option {{
            background: #1e272e;
            color: #fff;
        }}
        
        /* Risk Seviyesi Radio Düğmeleri */
        .risk-radios {{
            display: flex;
            gap: 6px;
        }}
        .risk-pill {{
            flex: 1;
            text-align: center;
            padding: 6px 4px;
            font-size: 10.5px;
            font-weight: 600;
            border-radius: 6px;
            background: rgba(255, 255, 255, 0.05);
            border: 1px solid rgba(255, 255, 255, 0.1);
            cursor: pointer;
            transition: all 0.2s;
        }}
        .risk-pill.active {{
            background: #ff4757;
            border-color: #ff4757;
            color: #fff;
            box-shadow: 0 0 10px rgba(255, 71, 87, 0.5);
        }}
        
        /* Hızlı Kara Nokta Listesi */
        .top-list {{
            max-height: 160px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 5px;
            padding-right: 4px;
        }}
        .top-item {{
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid rgba(255, 255, 255, 0.06);
            padding: 6px 9px;
            border-radius: 6px;
            font-size: 11px;
            cursor: pointer;
            display: flex;
            justify-content: space-between;
            align-items: center;
            transition: background 0.2s;
        }}
        .top-item:hover {{
            background: rgba(255, 71, 87, 0.15);
            border-color: #ff4757;
        }}
        .top-name {{
            font-weight: 600;
            color: #f1f2f6;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            max-width: 220px;
        }}
        .top-score {{
            font-weight: 700;
            color: #ff4757;
            background: rgba(255, 71, 87, 0.15);
            padding: 1px 6px;
            border-radius: 4px;
        }}
        
        /* Custom Popup Tasarımı */
        .leaflet-popup-content-wrapper {{
            background: rgba(20, 24, 33, 0.95) !important;
            backdrop-filter: blur(10px);
            color: #fff !important;
            border-radius: 10px !important;
            border: 1px solid rgba(255, 255, 255, 0.15) !important;
            box-shadow: 0 10px 30px rgba(0,0,0,0.6) !important;
            padding: 0 !important;
        }}
        .leaflet-popup-content {{
            margin: 14px 16px !important;
            line-height: 1.4 !important;
            font-size: 12px !important;
        }}
        .popup-header {{
            border-bottom: 1px solid rgba(255, 255, 255, 0.1);
            padding-bottom: 8px;
            margin-bottom: 8px;
        }}
        .popup-title {{
            font-size: 14px;
            font-weight: 700;
            color: #ffffff;
        }}
        .popup-badge {{
            display: inline-block;
            font-size: 10px;
            font-weight: 700;
            padding: 2px 7px;
            border-radius: 4px;
            margin-top: 4px;
            text-transform: uppercase;
        }}
        .popup-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 6px;
            margin: 8px 0;
        }}
        .popup-cell {{
            background: rgba(255, 255, 255, 0.05);
            padding: 6px 8px;
            border-radius: 5px;
        }}
        .popup-cell-label {{
            font-size: 9.5px;
            color: #a4b0be;
            text-transform: uppercase;
        }}
        .popup-cell-val {{
            font-size: 12px;
            font-weight: 700;
            color: #fff;
            margin-top: 1px;
        }}
        .popup-link {{
            display: block;
            text-align: center;
            background: #1e90ff;
            color: #fff !important;
            text-decoration: none;
            padding: 6px 10px;
            border-radius: 5px;
            font-size: 11px;
            font-weight: 600;
            margin-top: 8px;
            transition: background 0.2s;
        }}
        .popup-link:hover {{
            background: #3742fa;
        }}
        
        /* Harita Sağ Üst Katman Seçici */
        .layer-selector {{
            position: absolute;
            top: 20px;
            right: 20px;
            z-index: 1000;
            background: rgba(25, 30, 42, 0.85);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.15);
            border-radius: 8px;
            padding: 6px;
            display: flex;
            gap: 4px;
        }}
        .layer-btn {{
            background: transparent;
            border: none;
            color: #a4b0be;
            font-size: 11px;
            font-weight: 600;
            padding: 5px 10px;
            border-radius: 5px;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .layer-btn.active {{
            background: #2f3542;
            color: #fff;
        }}
        
        /* Scrollbar */
        ::-webkit-scrollbar {{
            width: 5px;
        }}
        ::-webkit-scrollbar-track {{
            background: rgba(0, 0, 0, 0.2);
        }}
        ::-webkit-scrollbar-thumb {{
            background: rgba(255, 255, 255, 0.2);
            border-radius: 4px;
        }}
    </style>
</head>
<body>

    <div id="map"></div>

    <!-- Katman Seçici -->
    <div class="layer-selector">
        <button class="layer-btn active" onclick="switchBaseMap('esri_hybrid')">Esri Uydu (Hibrit)</button>
        <button class="layer-btn" onclick="switchBaseMap('esri_street')">Esri Sokak</button>
        <button class="layer-btn" onclick="switchBaseMap('esri_topo')">Esri Topoğrafya</button>
        <button class="layer-btn" onclick="switchBaseMap('esri_dark')">Esri Karanlık</button>
        <button class="layer-btn" onclick="switchBaseMap('esri_light')">Esri Açık</button>
    </div>

    <!-- Sol Kontrol Paneli -->
    <div class="glass-panel">
        <div class="panel-header">
            <h1>İstanbul Yol Güvenliği ve Kara Nokta Denetimi</h1>
            <p>Eğim Haritası • OSM Topolojisi • İBB Trafik Sensör Füzyonu</p>
        </div>
        
        <div class="panel-body">
            <!-- Canlı İstatistikler -->
            <div class="kpi-row">
                <div class="kpi-card">
                    <div class="kpi-val" id="kpi-visible">0</div>
                    <div class="kpi-label">Görünen Kara Nokta</div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-val blue" id="kpi-avg-risk">0.0</div>
                    <div class="kpi-label">Ortalama Risk Skoru</div>
                </div>
            </div>

            <!-- Problem Türleri Çoklu Seçim Filtresi -->
            <div class="filter-section">
                <h3>
                    <span>PROBLEM TÜRLERİ</span>
                    <span class="filter-btn-toggle" onclick="toggleAllKinds()">Tümünü Aç/Kapat</span>
                </h3>
                <div class="problem-toggles">
                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #e74c3c; color: #e74c3c;"></span>
                            <span>Aşırı Eğim (G ≥ %8)</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-egim">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-egim" checked onchange="applyFilters()">
                        </div>
                    </label>

                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #e67e22; color: #e67e22;"></span>
                            <span>Keskin Kurp (R ≤ 75m)</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-kurp">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-kurp" checked onchange="applyFilters()">
                        </div>
                    </label>

                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #3498db; color: #3498db;"></span>
                            <span>Dar Kesit / Şişe Boynu</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-genislik">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-genislik" checked onchange="applyFilters()">
                        </div>
                    </label>

                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #9b59b6; color: #9b59b6;"></span>
                            <span>Düşey Eğim Kırılması</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-kirilma">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-kirilma" checked onchange="applyFilters()">
                        </div>
                    </label>

                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #f1c40f; color: #f1c40f;"></span>
                            <span>Dar Açılı Kör Kavşak</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-kavsak">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-kavsak" checked onchange="applyFilters()">
                        </div>
                    </label>

                    <label class="toggle-item">
                        <div class="toggle-left">
                            <span class="color-dot" style="background: #95a5a6; color: #95a5a6;"></span>
                            <span>Ağ İçi Çıkmaz Sokak</span>
                        </div>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <span class="toggle-badge" id="badge-cikmaz">0</span>
                            <input type="checkbox" class="toggle-checkbox" id="chk-cikmaz" checked onchange="applyFilters()">
                        </div>
                    </label>
                </div>
            </div>

            <!-- Yol Hiyerarşisi Filtresi -->
            <div class="filter-section">
                <h3>YOL HİYERARŞİSİ</h3>
                <div class="risk-radios">
                    <div class="risk-pill active" id="rh-all" onclick="setHierarchyFilter('all')">Tümü</div>
                    <div class="risk-pill" id="rh-arter" onclick="setHierarchyFilter('Ana Arter')">Ana Arter</div>
                    <div class="risk-pill" id="rh-cadde" onclick="setHierarchyFilter('Toplayıcı Cadde')">Cadde</div>
                    <div class="risk-pill" id="rh-sokak" onclick="setHierarchyFilter('Ara Sokak')">Ara Sokak</div>
                </div>
            </div>

            <!-- Risk Seviyesi Filtresi -->
            <div class="filter-section">
                <h3>RİSK SEVİYESİ</h3>
                <div class="risk-radios">
                    <div class="risk-pill active" id="rp-all" onclick="setRiskFilter('all')">Tümü</div>
                    <div class="risk-pill" id="rp-yuksek" onclick="setRiskFilter('yuksek')">≥ 55 Yüksek</div>
                    <div class="risk-pill" id="rp-kritik" onclick="setRiskFilter('kritik')">≥ 75 Kritik</div>
                    <div class="risk-pill" id="rp-ekstrem" onclick="setRiskFilter('ekstrem')">≥ 85 Ekstrem</div>
                </div>
            </div>

            <!-- İlçe Seçici -->
            <div class="filter-section">
                <h3>İLÇE ODAKLANMA</h3>
                <select class="select-input" id="sel-ilce" onchange="onDistrictChange()">
                    <option value="all">Tüm İstanbul (39 İlçe)</option>
                </select>
            </div>

            <!-- Cadde / Sokak Arama -->
            <div class="filter-section">
                <h3>CADDE / SOKAK / MAHALLE ARA</h3>
                <input type="text" class="text-input" id="txt-search" placeholder="Örn: Barbaros, Çamlıca, Alemdağ..." oninput="applyFilters()">
            </div>

            <!-- En Kritik Kara Noktalar Hızlı Liste -->
            <div class="filter-section">
                <h3>EN YÜKSEK RİSKLİ KARA NOKTALAR</h3>
                <div class="top-list" id="top-blackspots-list">
                    <!-- Dinamik Doldurulur -->
                </div>
            </div>
        </div>
    </div>

    <!-- Leaflet JS -->
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

    <script>
        // Veri Seti
        const RAW_POINTS = {points_json};
        const ILCE_DATA = {ilce_json};

        // Kind Tanımları
        const KIND_META = {{
            1: {{ name: "Aşırı Eğim", color: "#e74c3c", unit: "%", chk: "chk-egim", badge: "badge-egim" }},
            2: {{ name: "Keskin Kurp", color: "#e67e22", unit: "m", chk: "chk-kurp", badge: "badge-kurp" }},
            3: {{ name: "Dar Kesit / Şişe Boynu", color: "#3498db", unit: "m", chk: "chk-genislik", badge: "badge-genislik" }},
            4: {{ name: "Düşey Eğim Kırılması", color: "#9b59b6", unit: "%", chk: "chk-kirilma", badge: "badge-kirilma" }},
            5: {{ name: "Dar Açılı Kavşak", color: "#f1c40f", unit: "°", chk: "chk-kavsak", badge: "badge-kavsak" }},
            6: {{ name: "Ağ İçi Çıkmaz Sokak", color: "#95a5a6", unit: "", chk: "chk-cikmaz", badge: "badge-cikmaz" }},
            7: {{ name: "Dönüş Cebi", color: "#1abc9c", unit: "m", chk: "chk-cikmaz", badge: "badge-cikmaz" }}
        }};

        // Harita Başlangıcı
        const map = L.map('map', {{
            center: [41.025, 29.020],
            zoom: 11,
            zoomControl: false,
            preferCanvas: true
        }});

        L.control.zoom({{ position: 'bottomright' }}).addTo(map);

        // Esri ArcGIS Altlık Haritaları
        const esriImagery = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
            attribution: 'Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS User Community',
            maxZoom: 19
        }});
        const esriLabels = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
            maxZoom: 19
        }});
        const esriRoads = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
            maxZoom: 19
        }});

        const baseMaps = {{
            esri_hybrid: L.layerGroup([esriImagery, esriRoads, esriLabels]),
            esri_street: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
                attribution: 'Tiles &copy; Esri &mdash; Source: Esri, DeLorme, NAVTEQ, USGS, Intermap, iPC, NRCAN, Esri Japan, METI, Esri China (Hong Kong), Esri (Thailand), TomTom, 2012',
                maxZoom: 19
            }}),
            esri_topo: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
                attribution: 'Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, TomTom, Intermap, iPC, USGS, FAO, NPS, NRCAN, GeoBase, Kadaster NL, Ordnance Survey, Esri Japan, METI, Esri China (Hong Kong), and the GIS User Community',
                maxZoom: 19
            }}),
            esri_dark: L.layerGroup([
                L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}', {{ maxZoom: 19 }}),
                L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}', {{ maxZoom: 19 }})
            ]),
            esri_light: L.layerGroup([
                L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{{z}}/{{y}}/{{x}}', {{ maxZoom: 19 }}),
                L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{{z}}/{{y}}/{{x}}', {{ maxZoom: 19 }})
            ])
        }};

        // Varsayılan olarak Esri Hibrit (Uydu + Yol/İsimler) yüklenir
        baseMaps.esri_hybrid.addTo(map);

        function switchBaseMap(type) {{
            document.querySelectorAll('.layer-btn').forEach(btn => btn.classList.remove('active'));
            event.target.classList.add('active');
            Object.values(baseMaps).forEach(layer => map.removeLayer(layer));
            baseMaps[type].addTo(map);
        }}

        // Canvas Katman Grubu
        const markersLayer = L.layerGroup().addTo(map);
        let currentRiskThreshold = 0; // Tumu
        let currentHierarchy = 'all';

        // Ilce Dropdown Doldurma
        const selIlce = document.getElementById('sel-ilce');
        const sortedIlceler = Object.keys(ILCE_DATA).sort();
        sortedIlceler.forEach(ilce => {{
            const opt = document.createElement('option');
            opt.value = ilce;
            opt.textContent = `${{ilce}} (${{ILCE_DATA[ilce].kritik.toLocaleString()}} Kara Nokta)`;
            selIlce.appendChild(opt);
        }});

        // Sayaclar ve Filtre Uygulama
        function applyFilters() {{
            markersLayer.clearLayers();

            const enabledKinds = new Set();
            for (let kid in KIND_META) {{
                const chk = document.getElementById(KIND_META[kid].chk);
                if (chk && chk.checked) {{
                    enabledKinds.add(parseInt(kid));
                }}
            }}

            const selectedIlce = selIlce.value;
            const searchTxt = document.getElementById('txt-search').value.toLowerCase().trim();

            let visibleCount = 0;
            let totalRisk = 0;
            const kindCounts = {{ 1:0, 2:0, 3:0, 4:0, 5:0, 6:0, 7:0 }};
            const topListItems = [];

            // Puanlari ve cizimleri isle
            RAW_POINTS.forEach(pt => {{
                // pt: [lat, lon, kid, val, risk, speed, veh, name, ilce, mahalle, tile, hiy]
                const [lat, lon, kid, val, risk, speed, veh, name, ilce, mahalle, tile, hiy] = pt;

                // Tur kontrolu
                if (!enabledKinds.has(kid)) return;
                // Risk kontrolu
                if (risk < currentRiskThreshold) return;
                // Hiyerarsi kontrolu
                if (currentHierarchy !== 'all') {{
                    if (currentHierarchy === 'Ara Sokak') {{
                        if (hiy !== 'Ara Sokak' && hiy !== 'Kritik Dar Boğaz / Çıkmaz') return;
                    }} else if (hiy !== currentHierarchy) {{
                        return;
                    }}
                }}
                // Ilce kontrolu
                if (selectedIlce !== 'all' && ilce !== selectedIlce) return;
                // Arama kontrolu
                if (searchTxt) {{
                    const fullStr = `${{name}} ${{ilce}} ${{mahalle}} ${{hiy}}`.toLowerCase();
                    if (!fullStr.includes(searchTxt)) return;
                }}

                visibleCount++;
                totalRisk += risk;
                kindCounts[kid] = (kindCounts[kid] || 0) + 1;

                if (topListItems.length < 30) {{
                    topListItems.push(pt);
                }}

                // Marker cizimi
                const meta = KIND_META[kid] || {{ name: "Kusur", color: "#fff", unit: "" }};
                const radius = risk >= 85 ? 6.5 : (risk >= 75 ? 5.0 : 4.0);
                
                const marker = L.circleMarker([lat, lon], {{
                    radius: radius,
                    fillColor: meta.color,
                    color: risk >= 80 ? '#ffffff' : meta.color,
                    weight: risk >= 80 ? 1.5 : 0.8,
                    opacity: 0.9,
                    fillOpacity: 0.85
                }});

                // Popup Icerigi
                const riskBadgeColor = risk >= 75 ? '#c0392b' : (risk >= 55 ? '#d35400' : '#27ae60');
                const riskBadgeText = risk >= 75 ? 'KRİTİK KARA NOKTA' : (risk >= 55 ? 'YÜKSEK RİSK' : 'ORTA RİSK');
                const caddeStr = name ? name : 'İsimsiz Yol/Aks';
                const gmapsUrl = `https://www.google.com/maps?q=${{lat}},${{lon}}`;

                marker.bindPopup(`
                    <div class="popup-header">
                        <div class="popup-title">${{caddeStr}}</div>
                        <span class="popup-badge" style="background:${{riskBadgeColor}};">${{riskBadgeText}} (Skor: ${{risk}})</span>
                    </div>
                    <div class="popup-grid">
                        <div class="popup-cell">
                            <div class="popup-cell-label">Kusur Türü</div>
                            <div class="popup-cell-val" style="color:${{meta.color}};">${{meta.name}}</div>
                        </div>
                        <div class="popup-cell">
                            <div class="popup-cell-label">Ölçülen Değer</div>
                            <div class="popup-cell-val">${{val}} ${{meta.unit}}</div>
                        </div>
                        <div class="popup-cell">
                            <div class="popup-cell-label">Yol Sınıfı</div>
                            <div class="popup-cell-val" style="font-size:11px; color:#70a1ff;">${{hiy}}</div>
                        </div>
                        <div class="popup-cell">
                            <div class="popup-cell-label">İşletme Hızı</div>
                            <div class="popup-cell-val">${{speed}} km/s</div>
                        </div>
                    </div>
                    <div style="font-size:11px; color:#cbd5e1; margin-top:4px;">
                        <b>Konum:</b> ${{ilce}} / ${{mahalle || 'Belirtilmemiş'}}<br>
                        <b>Pafta:</b> ${{tile || 'Mevcut Değil'}}
                    </div>
                    <a href="${{gmapsUrl}}" target="_blank" class="popup-link">📍 Google Haritalar'da Aç</a>
                `);

                markersLayer.addLayer(marker);
            }});

            // KPI Guncelle
            document.getElementById('kpi-visible').textContent = visibleCount.toLocaleString();
            document.getElementById('kpi-avg-risk').textContent = visibleCount > 0 ? (totalRisk / visibleCount).toFixed(1) : "0.0";

            // Rozet Sayilarini Guncelle
            document.getElementById('badge-egim').textContent = (kindCounts[1] || 0).toLocaleString();
            document.getElementById('badge-kurp').textContent = (kindCounts[2] || 0).toLocaleString();
            document.getElementById('badge-genislik').textContent = (kindCounts[3] || 0).toLocaleString();
            document.getElementById('badge-kirilma').textContent = (kindCounts[4] || 0).toLocaleString();
            document.getElementById('badge-kavsak').textContent = (kindCounts[5] || 0).toLocaleString();
            document.getElementById('badge-cikmaz').textContent = ((kindCounts[6] || 0) + (kindCounts[7] || 0)).toLocaleString();

            // Hizli Listeyi Guncelle
            renderTopList(topListItems);
        }}

        function renderTopList(items) {{
            const container = document.getElementById('top-blackspots-list');
            container.innerHTML = '';
            
            // En yuksek risk skoruna gore sirala
            items.sort((a, b) => b[4] - a[4]);

            items.slice(0, 15).forEach(pt => {{
                const [lat, lon, kid, val, risk, speed, veh, name, ilce] = pt;
                const meta = KIND_META[kid] || {{ name: "" }};
                const div = document.createElement('div');
                div.className = 'top-item';
                div.innerHTML = `
                    <div style="display:flex; flex-direction:column;">
                        <span class="top-name">${{name || 'İsimsiz Aks'}} (${{ilce}})</span>
                        <span style="font-size:9.5px; color:#a4b0be;">${{meta.name}}: ${{val}}${{meta.unit}} • ${{speed}} km/s</span>
                    </div>
                    <span class="top-score">${{risk}}</span>
                `;
                div.onclick = () => {{
                    map.setView([lat, lon], 17, {{ animate: true }});
                }};
                container.appendChild(div);
            }});
        }}

        // Risk Seviyesi Butonlari
        function setRiskFilter(level) {{
            ['rp-all', 'rp-yuksek', 'rp-kritik', 'rp-ekstrem'].forEach(id => {{
                document.getElementById(id).classList.remove('active');
            }});
            if (level === 'all') {{
                currentRiskThreshold = 0;
                document.getElementById('rp-all').classList.add('active');
            }} else if (level === 'yuksek') {{
                currentRiskThreshold = 55;
                document.getElementById('rp-yuksek').classList.add('active');
            }} else if (level === 'kritik') {{
                currentRiskThreshold = 75;
                document.getElementById('rp-kritik').classList.add('active');
            }} else if (level === 'ekstrem') {{
                currentRiskThreshold = 85;
                document.getElementById('rp-ekstrem').classList.add('active');
            }}
            applyFilters();
        }}

        // Yol Hiyerarsisi Butonlari
        function setHierarchyFilter(h) {{
            ['rh-all', 'rh-arter', 'rh-cadde', 'rh-sokak'].forEach(id => {{
                document.getElementById(id).classList.remove('active');
            }});
            currentHierarchy = h;
            if (h === 'all') {{
                document.getElementById('rh-all').classList.add('active');
            }} else if (h === 'Ana Arter') {{
                document.getElementById('rh-arter').classList.add('active');
            }} else if (h === 'Toplayıcı Cadde') {{
                document.getElementById('rh-cadde').classList.add('active');
            }} else if (h === 'Ara Sokak') {{
                document.getElementById('rh-sokak').classList.add('active');
            }}
            applyFilters();
        }}

        // Ilce Degistiginde Haritayi Odakla
        function onDistrictChange() {{
            const ilce = selIlce.value;
            if (ilce === 'all') {{
                map.setView([41.025, 29.020], 11);
            }} else if (ILCE_DATA[ilce]) {{
                map.setView([ILCE_DATA[ilce].lat, ILCE_DATA[ilce].lon], 13);
            }}
            applyFilters();
        }}

        // Tumunu Ac / Kapat
        let allKindsState = true;
        function toggleAllKinds() {{
            allKindsState = !allKindsState;
            ['chk-egim', 'chk-kurp', 'chk-genislik', 'chk-kirilma', 'chk-kavsak', 'chk-cikmaz'].forEach(id => {{
                const el = document.getElementById(id);
                if (el) el.checked = allKindsState;
            }});
            applyFilters();
        }}

        // Baslangic Calistirmasi
        applyFilters();
    </script>
</body>
</html>
"""
    with open(OUT_HTML, "w", encoding="utf-8") as fh:
        fh.write(html_content)
    print(f"   -> {OUT_HTML} basariyla olusturuldu.")
    
    try:
        shutil.copy2(OUT_HTML, DESKTOP_HTML)
        print(f"   -> Masaustune de basariyla kopyalandi: {DESKTOP_HTML}")
    except Exception as ex:
        print(f"   -> Masaustune kopyalama hatasi: {ex}")


def main():
    t0 = time.time()
    points, ilce_stats = prepare_map_data()
    build_html(points, ilce_stats)
    print(f"\nTum harita olusturma islemi tamamlandi. Gecen sure: {time.time()-t0:.1f} saniye.")


if __name__ == "__main__":
    main()
