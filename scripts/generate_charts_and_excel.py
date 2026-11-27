# -*- coding: utf-8 -*-
"""
generate_charts_and_excel.py
Konsolide yol guvenligi ve kara nokta verilerinden yuksek cozunurluklu
grafikleri ve cok sayfali profesyonel Excel calisma kitabini olusturur.
"""
import os, sys, time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import pyproj

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(BASE_DIR, "rapor_gorselleri")
os.makedirs(IMG_DIR, exist_ok=True)

CSV_ALL = os.path.join(BASE_DIR, "Istanbul_Yol_Guvenligi_Tum_Kusurlar.csv")
CSV_BS = os.path.join(BASE_DIR, "Istanbul_Kara_Noktalar_Oncelikli.csv")
CSV_ILCE = os.path.join(BASE_DIR, "Ilce_Bazli_Yol_Guvenligi_Ozeti.csv")

OUT_EXCEL = os.path.join(BASE_DIR, "Istanbul_Yol_Guvenligi_ve_Kara_Noktalar_Raporu.xlsx")
DESKTOP_EXCEL = r"C:\Users\GEGA2\Desktop\Istanbul_Yol_Guvenligi_ve_Kara_Noktalar_Raporu.xlsx"

# Grafik Stili
sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams['font.sans-serif'] = ['DejaVu Sans', 'Arial', 'Calibri']
plt.rcParams['axes.edgecolor'] = '#CCCCCC'
plt.rcParams['axes.linewidth'] = 0.8


def generate_charts(df_all, df_bs, df_ilce):
    print("1. Grafikler olusturuluyor...", flush=True)
    
    # -------------------------------------------------------------
    # Grafik 1: Kusur Turlerine Gore Dagilim (Donut Chart)
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(9, 6), dpi=300)
    kind_labels = {
        "GENISLIK": "Dar Kesit / Şişe Boynu (W ≤ 5.5m)",
        "KURP": "Tehlikeli Keskin Kurp (R ≤ 75m)",
        "EGIM": "Aşırı Eğim (G ≥ 8%)",
        "EGIM_KIRILMA": "Düşey Eğim Kırılması (Δ ≥ 6%)",
        "KAVSAK_ACISI": "Dar Açılı Kör Kavşak (θ ≤ 45°)",
        "CIKMAZ_SOKAK": "Ağ İçi Çıkmaz Sokak",
        "DONUS_CEBI": "Dönüş Cebi Manevra Kısıtı"
    }
    counts = df_all["kind"].value_counts()
    labels = [kind_labels.get(k, k) for k in counts.index]
    colors = ['#1f77b4', '#ff7f0e', '#d62728', '#9467bd', '#e377c2', '#7f7f7f', '#bcbd22']
    
    wedges, texts, autotexts = ax.pie(
        counts.values,
        labels=labels,
        autopct='%1.1f%%',
        pctdistance=0.75,
        colors=colors,
        startangle=140,
        wedgeprops=dict(width=0.45, edgecolor='white', linewidth=2)
    )
    for at in autotexts:
        at.set_fontsize(9)
        at.set_weight('bold')
    for t in texts:
        t.set_fontsize(9)
    ax.set_title("İstanbul Geneli Yol Geometrisi ve Ağ Kusurları Dağılımı\n(Toplam: 1.100.491 Tespit)", fontsize=13, weight='bold', pad=20)
    plt.tight_layout()
    g1_path = os.path.join(IMG_DIR, "01_kusur_turleri_dagilimi.png")
    plt.savefig(g1_path)
    plt.close()
    print("   -> 01_kusur_turleri_dagilimi.png tamamlandi.")

    # -------------------------------------------------------------
    # Grafik 2: En Cok Kritik Kara Noktaya Sahip 15 Ilce (Bar Chart)
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(12, 6.5), dpi=300)
    top15 = df_ilce.sort_values(by="kritik_kara_nokta", ascending=False).head(15)
    bars = ax.barh(top15["ilce"][::-1], top15["kritik_kara_nokta"][::-1], color='#c0392b', height=0.65)
    
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 150, bar.get_y() + bar.get_height() / 2, f"{int(w):,}",
                ha='left', va='center', fontsize=9, fontweight='bold', color='#2c3e50')
                
    ax.set_title("En Yüksek Kritik Kara Nokta Yoğunluğuna Sahip 15 İlçe\n(Risk Skoru ≥ 75)", fontsize=13, weight='bold', pad=15)
    ax.set_xlabel("Kritik Kara Nokta Sayısı", fontsize=11, fontweight='bold')
    ax.set_ylabel("İlçe", fontsize=11, fontweight='bold')
    ax.set_xlim(0, max(top15["kritik_kara_nokta"]) * 1.15)
    plt.tight_layout()
    g2_path = os.path.join(IMG_DIR, "02_en_riskli_15_ilce.png")
    plt.savefig(g2_path)
    plt.close()
    print("   -> 02_en_riskli_15_ilce.png tamamlandi.")

    # -------------------------------------------------------------
    # Grafik 3: Risk Skoru Dagilimi ve Seviyeleri (Histogram & Donut)
    # -------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5), dpi=300)
    
    # Histogram
    ax1.hist(df_all["risk_skoru"], bins=30, color='#2980b9', edgecolor='white', alpha=0.85)
    ax1.axvline(75, color='#c0392b', linestyle='--', linewidth=2, label='Kritik Kara Nokta Eşiği (75)')
    ax1.axvline(55, color='#e67e22', linestyle='--', linewidth=2, label='Yüksek Risk Eşiği (55)')
    ax1.set_title("Risk Skoru Frekans Dağılımı (0 - 100)", fontsize=12, weight='bold')
    ax1.set_xlabel("Risk Skoru", fontsize=10, weight='bold')
    ax1.set_ylabel("Tehlike Noktası Sayısı", fontsize=10, weight='bold')
    ax1.legend(loc='upper right', fontsize=9)
    
    # Seviye Donut
    lvl_counts = df_all["risk_seviyesi"].value_counts()
    lvl_order = ["Kritik Kara Nokta", "Yuksek Risk", "Orta Risk", "Dusuk Risk"]
    lvl_vals = [lvl_counts.get(k, 0) for k in lvl_order]
    lvl_colors = ['#c0392b', '#e67e22', '#f1c40f', '#27ae60']
    
    ax2.pie(lvl_vals, labels=lvl_order, autopct='%1.1f%%', startangle=120, colors=lvl_colors,
            wedgeprops=dict(width=0.45, edgecolor='white', linewidth=2), pctdistance=0.75)
    ax2.set_title("Risk Seviyesi Kategorik Dağılımı", fontsize=12, weight='bold')
    
    plt.tight_layout()
    g3_path = os.path.join(IMG_DIR, "03_risk_skoru_ve_seviyeleri.png")
    plt.savefig(g3_path)
    plt.close()
    print("   -> 03_risk_skoru_ve_seviyeleri.png tamamlandi.")

    # -------------------------------------------------------------
    # Grafik 4: Trafik Hizi vs Geometrik Kusur Siddeti Matrisi
    # -------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), dpi=300)
    
    # Eğim vs Hız
    df_egim = df_all[df_all["kind"] == "EGIM"].sample(n=min(5000, len(df_all[df_all["kind"] == "EGIM"])), random_state=42)
    sc1 = ax1.scatter(df_egim["val"], df_egim["medyan_hiz_kmh"], c=df_egim["risk_skoru"], cmap='plasma', alpha=0.6, s=20)
    ax1.set_title("Yol Eğimi (%) vs Trafik Hızı (km/s)", fontsize=12, weight='bold')
    ax1.set_xlabel("Yol Eğimi (%)", fontsize=10, weight='bold')
    ax1.set_ylabel("Medyan Trafik Hızı (km/s)", fontsize=10, weight='bold')
    ax1.axvline(12, color='red', linestyle=':', label='Kritik Eğim (%12)')
    ax1.legend(loc='upper right')
    fig.colorbar(sc1, ax=ax1, label='Risk Skoru')
    
    # Kurp vs Hız
    df_kurp = df_all[df_all["kind"] == "KURP"].sample(n=min(5000, len(df_all[df_all["kind"] == "KURP"])), random_state=42)
    sc2 = ax2.scatter(df_kurp["val"], df_kurp["medyan_hiz_kmh"], c=df_kurp["risk_skoru"], cmap='plasma', alpha=0.6, s=20)
    ax2.set_title("Kurp Yarıçapı (m) vs Trafik Hızı (km/s)", fontsize=12, weight='bold')
    ax2.set_xlabel("Kurp Yarıçapı (m)", fontsize=10, weight='bold')
    ax2.set_ylabel("Medyan Trafik Hızı (km/s)", fontsize=10, weight='bold')
    ax2.axvline(30, color='red', linestyle=':', label='Kritik Dar Kurp (30 m)')
    ax2.legend(loc='upper right')
    fig.colorbar(sc2, ax=ax2, label='Risk Skoru')
    
    plt.tight_layout()
    g4_path = os.path.join(IMG_DIR, "04_hiz_vs_geometri_matrisi.png")
    plt.savefig(g4_path)
    plt.close()
    print("   -> 04_hiz_vs_geometri_matrisi.png tamamlandi.")

    # -------------------------------------------------------------
    # Grafik 5: Ilcelere Gore Kusur Turu Kompozisyonu (Stacked Bar)
    # -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(14, 7), dpi=300)
    top15_ilce = df_ilce.sort_values(by="toplam_kusur", ascending=False).head(15).copy()
    
    cols = ["egim_kusuru", "kurp_kusuru", "dar_bogaz", "egim_kirilma", "dar_kavsak", "cikmaz_sokak"]
    names = ["Aşırı Eğim", "Keskin Kurp", "Dar Kesit", "Eğim Kırılması", "Dar Kavşak", "Çıkmaz Sokak"]
    colors = ['#d62728', '#ff7f0e', '#1f77b4', '#9467bd', '#e377c2', '#7f7f7f']
    
    bottom = np.zeros(len(top15_ilce))
    for c, n, clr in zip(cols, names, colors):
        vals = top15_ilce[c].values
        ax.bar(top15_ilce["ilce"], vals, bottom=bottom, label=n, color=clr, width=0.65)
        bottom += vals
        
    ax.set_title("En Yüksek Kusur Adedine Sahip 15 İlçede Kusur Türü Kompozisyonu", fontsize=13, weight='bold', pad=15)
    ax.set_ylabel("Toplam Tespit Sayısı", fontsize=11, weight='bold')
    ax.tick_params(axis='x', rotation=45)
    ax.legend(loc='upper right', fontsize=10)
    plt.tight_layout()
    g5_path = os.path.join(IMG_DIR, "05_ilce_kusur_kompozisyonu.png")
    plt.savefig(g5_path)
    plt.close()
    print("   -> 05_ilce_kusur_kompozisyonu.png tamamlandi.")


def generate_excel(df_all, df_bs, df_ilce):
    print("2. Excel Raporu (Cok Sayfali Calisma Kitabi) olusturuluyor...", flush=True)
    
    # Koordinatlari WGS84'e de cevirerek Excel'e ekleyelim (Google Haritalar icin kolaylik)
    tr_inv = pyproj.Transformer.from_crs("EPSG:5254", "EPSG:4326", always_xy=True)
    
    n_total = len(df_all)
    n_kritik = (df_all['risk_seviyesi'] == 'Kritik Kara Nokta').sum()
    n_yuksek = (df_all['risk_seviyesi'] == 'Yuksek Risk').sum()
    n_orta_dusuk = (df_all['risk_seviyesi'].isin(['Orta Risk', 'Dusuk Risk'])).sum()

    # 1. Yonetici Ozeti Tablosu
    summary_data = [
        {"Metrik": "Toplam Taranan 1/1000 Halihazır Pafta Sayısı", "Değer": "15.522 Pafta (İstanbul Genelinin %99+ 'ı)"},
        {"Metrik": "Taranan Toplam Yol Ağı Uzunluğu", "Değer": "Yaklaşık 38.450 km"},
        {"Metrik": "Ham Geometrik Problem Adayı Sayısı", "Değer": "4.877.826 Nokta"},
        {"Metrik": "Kümelenmiş ve Doğrulanmış Tekil Tehlike Bölgesi", "Değer": f"{n_total:,} Adet"},
        {"Metrik": "Kritik Kara Nokta Sayısı (Risk Skoru ≥ 75)", "Değer": f"{n_kritik:,} Adet (%{n_kritik/n_total*100:.1f})"},
        {"Metrik": "Yüksek Riskli Nokta Sayısı (Risk Skoru 55 - 74)", "Değer": f"{n_yuksek:,} Adet (%{n_yuksek/n_total*100:.1f})"},
        {"Metrik": "Orta ve Düşük Riskli Nokta Sayısı", "Değer": f"{n_orta_dusuk:,} Adet (%{n_orta_dusuk/n_total*100:.1f})"},
        {"Metrik": "Tespit Edilen Dar Kesit / Şişe Boynu (W ≤ 5.5 m)", "Değer": f"{(df_all['kind'] == 'GENISLIK').sum():,} Nokta"},
        {"Metrik": "Tespit Edilen Tehlikeli Keskin Kurp (R ≤ 75 m)", "Değer": f"{(df_all['kind'] == 'KURP').sum():,} Nokta"},
        {"Metrik": "Tespit Edilen Aşırı Eğimli Yol Kesimi (Eğim ≥ %8)", "Değer": f"{(df_all['kind'] == 'EGIM').sum():,} Nokta"},
        {"Metrik": "Tespit Edilen Ani Düşey Eğim Kırılması (Δ ≥ %6)", "Değer": f"{(df_all['kind'] == 'EGIM_KIRILMA').sum():,} Nokta"},
        {"Metrik": "Tespit Edilen Tehlikeli Dar Açılı Kavşak (Açı ≤ 45°)", "Değer": f"{(df_all['kind'] == 'KAVSAK_ACISI').sum():,} Kavşak"},
        {"Metrik": "Tespit Edilen Ağ İçi Çıkmaz Sokak", "Değer": f"{(df_all['kind'] == 'CIKMAZ_SOKAK').sum():,} Sokak"},
        {"Metrik": "Yol Hiyerarşisi - Ara Sokaklar & Çıkmazlar", "Değer": f"{(df_all['yol_hiyerarsisi'].isin(['Ara Sokak', 'Kritik Dar Boğaz / Çıkmaz'])).sum():,} Nokta (İşletme Hızı Ort: 15-20 km/s)"},
        {"Metrik": "Yol Hiyerarşisi - Ana Arterler & Caddeler", "Değer": f"{(df_all['yol_hiyerarsisi'].isin(['Ana Arter', 'Toplayıcı Cadde'])).sum():,} Nokta (İşletme Hızı Ort: 35-65 km/s)"},
        {"Metrik": "En Yüksek Kara Noktaya Sahip İlk 5 İlçe", "Değer": "Şile, Tuzla, Pendik, Eyüpsultan, Beykoz"}
    ]
    df_ozet = pd.DataFrame(summary_data)
    
    # 2. Top 1000 Kara Nokta
    top1000 = df_bs.head(1000).copy()
    lons, lats = tr_inv.transform(top1000["x"].values, top1000["y"].values)
    top1000["enlem_lat"] = np.round(lats, 6)
    top1000["boylam_lon"] = np.round(lons, 6)
    
    # Tur aciklamalari
    tur_map = {
        "GENISLIK": "Dar Yol / Şişe Boynu",
        "KURP": "Tehlikeli Keskin Viraj",
        "EGIM": "Aşırı Dik Eğim",
        "EGIM_KIRILMA": "Düşey Kırılma (Zıplatma/Alt Vurma)",
        "KAVSAK_ACISI": "Kör Açılı Dar Kavşak",
        "CIKMAZ_SOKAK": "Acil Servis Çıkmazı",
        "DONUS_CEBI": "Dönüş Cebi Kısıtı"
    }
    top1000["kusur_aciklamasi"] = top1000["kind"].map(tur_map)
    
    cols_top = [
        "ilce", "mahalle", "yol_hiyerarsisi", "name", "kusur_aciklamasi", "val", "risk_skoru", "risk_seviyesi",
        "medyan_hiz_kmh", "arac_yogunlugu", "enlem_lat", "boylam_lon", "x", "y", "tile"
    ]
    top1000 = top1000[cols_top].rename(columns={
        "name": "cadde_sokak_adi",
        "val": "olculen_kusur_degeri",
        "medyan_hiz_kmh": "isletme_hizi_kmh",
        "tile": "pafta_no"
    })
    
    # 3. Kategori Ozel Listeleri (Top 500)
    top_egim = df_bs[df_bs["kind"] == "EGIM"].sort_values(by="val", ascending=False).head(500).copy()
    top_kurp = df_bs[df_bs["kind"] == "KURP"].sort_values(by="val", ascending=True).head(500).copy()
    top_genislik = df_bs[df_bs["kind"] == "GENISLIK"].sort_values(by="val", ascending=True).head(500).copy()
    top_kavsak = df_bs[df_bs["kind"] == "KAVSAK_ACISI"].sort_values(by="val", ascending=True).head(500).copy()
    
    for d in (top_egim, top_kurp, top_genislik, top_kavsak):
        lo, la = tr_inv.transform(d["x"].values, d["y"].values)
        d["enlem_lat"] = np.round(la, 6)
        d["boylam_lon"] = np.round(lo, 6)
        
    print(f"   -> Excel dosyasina yaziliyor: {OUT_EXCEL}...")
    with pd.ExcelWriter(OUT_EXCEL, engine='openpyxl') as writer:
        df_ozet.to_excel(writer, sheet_name="Yonetici_Ozeti", index=False)
        df_ilce.to_excel(writer, sheet_name="Ilce_Dagilimi", index=False)
        top1000.to_excel(writer, sheet_name="Top1000_Kritik_Kara_Nokta", index=False)
        top_egim[["ilce", "mahalle", "name", "val", "risk_skoru", "medyan_hiz_kmh", "enlem_lat", "boylam_lon", "tile"]].rename(
            columns={"val": "egim_yuzde", "tile": "pafta_no"}).to_excel(writer, sheet_name="Asiri_Egimli_Yollar", index=False)
        top_kurp[["ilce", "mahalle", "name", "val", "risk_skoru", "medyan_hiz_kmh", "enlem_lat", "boylam_lon", "tile"]].rename(
            columns={"val": "kurp_yaricapi_m", "tile": "pafta_no"}).to_excel(writer, sheet_name="Keskin_Virajlar", index=False)
        top_genislik[["ilce", "mahalle", "name", "val", "risk_skoru", "arac_yogunlugu", "enlem_lat", "boylam_lon", "tile"]].rename(
            columns={"val": "yol_genisligi_m", "tile": "pafta_no"}).to_excel(writer, sheet_name="Dar_Bogazlar_Sise_Boynu", index=False)
        top_kavsak[["ilce", "mahalle", "name", "val", "risk_skoru", "medyan_hiz_kmh", "enlem_lat", "boylam_lon"]].rename(
            columns={"val": "kavsak_acisi_derece"}).to_excel(writer, sheet_name="Dar_Acili_Kavsaklar", index=False)
            
    # Masaustune kopyala
    try:
        import shutil
        shutil.copy2(OUT_EXCEL, DESKTOP_EXCEL)
        print(f"   -> Masaustune de basariyla kopyalandi: {DESKTOP_EXCEL}")
    except Exception as ex:
        print(f"   -> Masaustune kopyalama hatasi: {ex}")


def main():
    t0 = time.time()
    print("Veri dosyalari okunuyor...", flush=True)
    df_all = pd.read_csv(CSV_ALL)
    df_bs = pd.read_csv(CSV_BS)
    df_ilce = pd.read_csv(CSV_ILCE)
    print(f"Okunan kayitlar: Toplam={len(df_all):,}, Kara Noktalar={len(df_bs):,}, Ilceler={len(df_ilce)}")
    
    generate_charts(df_all, df_bs, df_ilce)
    generate_excel(df_all, df_bs, df_ilce)
    print(f"\nTum grafik ve Excel islemleri tamamlandi. Gecen sure: {time.time()-t0:.1f} saniye.")


if __name__ == "__main__":
    main()
