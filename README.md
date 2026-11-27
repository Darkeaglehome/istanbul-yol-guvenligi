# İstanbul Yol Güvenliği ve Geometrik Kusur Analizi

**İstanbul'un 39 ilçesinde, 15.522 adet 1/1000 ölçekli halihazır paftanın 3B yol geometrisi, OpenStreetMap yol ağı topolojisi ve İBB trafik sensör verileriyle üretilmiş kara nokta (blackspot) analizi.**

[English version →](README.en.md) · [Canlı Harita](https://darkeaglehome.github.io/istanbul-yol-guvenligi/) · [Metodoloji](docs/METODOLOJI_YOL_GUVENLIGI.md)

---

## Özet

Bu proje, bir yol ağını yalnızca "yoğun trafik" üzerinden değil, **fiziksel geometrisi** üzerinden de okumayı amaçlar: aşırı eğimli kesimler, keskin virajlar, dar kesitler/şişe boyunları, düşey eğim kırılmaları, dar açılı kör kavşaklar ve ağ içi çıkmaz sokaklar. Kusur noktaları, hız ve araç hacmiyle ağırlıklandırılarak 0–100 arası bir **Risk Skoru** üretilir.

| Gösterge | Değer |
| :--- | ---: |
| İncelenen ilçe | **39** |
| Tespit edilen geometrik kusur noktası | **~1,1 milyon** (1.100.477) |
| Kritik kara nokta (Risk ≥ 75) | **142.458** |
| Yüksek riskli nokta (Risk 55–74) | **587.028** |
| Ortalama risk skoru | **59,4 / 100** |
| İnteraktif haritada gösterilen nokta | **34.537** |
| İşlenen ham veri hacmi | **~1,4 GB** |

En çok kritik kara noktaya sahip ilçeler: **Şile (18.668)**, **Beykoz (9.427)**, **Çatalca (8.657)**, **Silivri (8.250)**, **Sarıyer (6.235)**.
Ortalama risk skoru en yüksek ilçeler: **Bakırköy (62,6)**, **Zeytinburnu (62,6)**, **Kadıköy (62,5)**, **Bayrampaşa (61,8)**, **Ataşehir (61,2)**.

---

## İnteraktif Harita

**[darkeaglehome.github.io/istanbul-yol-guvenligi](https://darkeaglehome.github.io/istanbul-yol-guvenligi/)**

Tek bir HTML dosyasıdır (`index.html`, ~4,4 MB), kurulum gerektirmez; tarayıcıda doğrudan açılır.

**Özellikler**

- 6 kusur türü için renk kodlu nokta katmanı ve tek tek açılıp kapatılabilen filtreler
- Risk eşiği filtreleri: Tümü / ≥ 55 Yüksek / ≥ 75 Kritik / ≥ 85 Ekstrem
- Yol hiyerarşisi filtresi: Ana Arter / Toplayıcı Cadde / Ara Sokak
- İlçe odaklanma menüsü (haritayı ilçe merkezine uçurur)
- Cadde, sokak ve mahalle adına göre anlık arama
- Noktaya tıklandığında: kusur türü, ölçülen değer, yol sınıfı, işletme hızı, ilçe/mahalle, pafta ve Google Haritalar bağlantısı
- En yüksek riskli kara noktalar için tıklanabilir hızlı liste
- 5 altlık harita: Esri Uydu (Hibrit), Sokak, Topoğrafya, Karanlık, Açık

**Not:** Altlık harita karoları Esri ArcGIS çevrimiçi servislerinden, Leaflet ise unpkg CDN'den yüklenir; haritanın çalışması için internet bağlantısı gerekir.

---

## Veri Kaynakları

| Veri | Format | Kapsam |
| :--- | :--- | :--- |
| 1/1000 Halihazır DGN Altlıkları | DGN v8 (`Yol_Sose`, `Yol_Kaldirim_kenari_bordurtasi`, `Y_Kot_Noktasi`, `Y_Cadde_Yol`) | 15.522 pafta (2017) |
| OSM Yol Ağı Topolojisi | OSM PBF / GeoJSONL (`highway=*`) | ~125 MB, ~88.000 düğüm |
| İBB Trafik Hız ve Hacim Verisi | JSON / Geohash (`AVERAGE_SPEED`, `NUMBER_OF_VEHICLES`) | 552 MB, 2.400 sensör |
| İETT Durak ve İlçe Referansı | CSV (TM30) | 15.941 durak, 39 ilçe |

---

## Metodoloji (özet)

Tüm ayrıntı, eşik değerleri ve formüller: **[docs/METODOLOJI_YOL_GUVENLIGI.md](docs/METODOLOJI_YOL_GUVENLIGI.md)**

**1. Geometrik kusur çıkarımı** (`scripts/geom_lib.py`)

- **Boyuna eğim:** yol ekseni 5 m aralıkla yeniden örneklenir, kot profili 3'lü medyan filtreyle temizlenir, `g = (dZ/ds) × 100`. Eşik: ≥ %8 / ≥ %12 / ≥ %16.
- **Yatay kurp yarıçapı:** ardışık teğet vektörler arasındaki sapma açısından `R = ds / |dθ|`. Eşik: ≤ 75 m / ≤ 35 m / ≤ 15 m.
- **Net enkesit genişliği:** normal doğrultusunda karşı bordür/sınır mesafesi KD-Tree ile aranır. Eşik: ≤ 5,5 m / ≤ 3,5 m.
- **Düşey eğim kırılması:** `Δ = |g(i+1) − g(i)|`, eşik ≥ %6.
- **Kavşak açısı:** düğümde birleşen vektörlerin dar açısı, eşik ≤ 45°.
- **Çıkmaz sokaklar:** OSM topolojisinde derece-1 düğümler.

**2. Risk skoru** — AASHTO ve KGM yaklaşımıyla 0–100:

```
Risk Skoru = Geometri Taban Puanı + Hız Çarpanı + Hacim Çarpanı + Fonksiyon Puanı
```

Sınıflandırma: **≥ 75** kritik kara nokta · **55–74** yüksek riskli · **35–54** orta · **< 35** düşük.

---

## Depo Yapısı

```
.
├── index.html                  # İnteraktif Leaflet haritası (GitHub Pages giriş sayfası)
├── README.md                   # Bu dosya (Türkçe)
├── README.en.md                # English version
├── data/
│   └── Ilce_Bazli_Yol_Guvenligi_Ozeti.csv   # 39 ilçe konsolide özet tablo
├── docs/
│   ├── METODOLOJI_YOL_GUVENLIGI.md          # Ayrıntılı metodoloji
│   ├── Istanbul_Geneli_Yol_Guvenligi_ve_Geometrik_Kusurlar_Raporu.docx
│   └── Istanbul_Yol_Guvenligi_ve_Kara_Noktalar_Raporu.xlsx
└── scripts/
    ├── generate_interactive_map.py   # HTML haritayı üretir
    ├── geom_lib.py                   # Geometri/kusur çıkarım kütüphanesi
    ├── aggregate_hazards.py          # Kusur noktalarını birleştirir, risk skorlar
    ├── osm_topology.py               # OSM kavşak/çıkmaz topolojisi
    ├── osm_extract.py                # PBF'den İstanbul yol ağını çıkarır
    ├── traffic_agg.py                # İBB sensör verisini geohash bazında toplar
    ├── scan_index.py / pafta_index  # DGN pafta envanteri ve tile eşlemesi
    ├── crs_check.py                  # Koordinat sistemi doğrulaması
    ├── run_geom.py                   # Geometri çıkarımını toplu çalıştırır
    ├── generate_charts_and_excel.py  # Grafikler + Excel çalışma kitabı
    └── generate_word_report.py       # Word raporu
```

---

## Çıktılar

- **Word raporu** (`docs/…Geometrik_Kusurlar_Raporu.docx`): 6 bölüm, kurumsal mizanpaj, 5 grafik, 39 ilçe tablosu ve eylem planı.
- **Excel çalışma kitabı** (`docs/…Kara_Noktalar_Raporu.xlsx`): 7 sayfa — `Yonetici_Ozeti`, `Ilce_Dagilimi`, `Top1000_Kritik_Kara_Nokta`, `Asiri_Egimli_Yollar`, `Keskin_Virajlar`, `Dar_Bogazlar_Sise_Boynu`, `Dar_Acili_Kavsaklar`.
- **İnteraktif harita** (`index.html`).
- **İlçe özeti** (`data/Ilce_Bazli_Yol_Guvenligi_Ozeti.csv`): 17 sütun, ham kusur sayıları dahil.

> **Depoda yer almayan dosyalar:** Ham DGN altlıkları, OSM PBF (~650 MB), İBB trafik JSON'u (~550 MB) ve tam kusur listeleri (`Istanbul_Yol_Guvenligi_Tum_Kusurlar.csv` 187 MB, `Istanbul_Kara_Noktalar_Oncelikli.csv` 127 MB) lisans/boyut nedeniyle depoya dahil edilmemiştir. Betikler bu dosyaları aynı dizinde bekler.

---

## Yerel Çalıştırma

Harita için kurulum gerekmez:

```bash
git clone https://github.com/Darkeaglehome/istanbul-yol-guvenligi.git
cd istanbul-yol-guvenligi
# index.html dosyasını tarayıcıda açın, ya da:
python -m http.server 8000   # http://localhost:8000
```

Haritayı yeniden üretmek için (ham veriler gereklidir):

```bash
pip install pandas numpy pyproj geopandas shapely scipy openpyxl python-docx matplotlib
python scripts/generate_interactive_map.py
```

> Betikler, veri dosyalarını kendi dizinlerinde (`scripts/`) arar; çalıştırmadan önce ham CSV'leri o dizine kopyalayın veya `BASE_DIR` değişkenini düzenleyin.

---

## Lisans ve Atıf

Kod MIT lisansı altında paylaşılabilir. Altlık veriler kendi kaynaklarının lisanslarına tabidir: İBB Açık Veri Portalı, OpenStreetMap katkıcıları (ODbL) ve Esri ArcGIS Online (harita karoları). Rapor ve harita, akademik/planlama amaçlı analiz çıktısıdır; saha doğrulaması yapılmadan nihai mühendislik kararı için kullanılmamalıdır.
