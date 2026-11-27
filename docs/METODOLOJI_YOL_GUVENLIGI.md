# İstanbul Geneli Yol Geometrisi ve Yol Güvenliği Kara Nokta Analizi Metodolojisi

Bu doküman, İstanbul Büyükşehir Belediyesi sınırları içerisindeki yol ağının **1/1000 ölçekli 3 Boyutlu Sayısal Halihazır Harita (DGN)**, **OpenStreetMap (OSM) Yol Ağı Topolojisi** ve **İBB Trafik Sensör (Geohash)** verileriyle incelenmesi sürecini, veri mimarisini ve risk skorlama metodolojisini detaylandırmaktadır.

---

## 1. Veri Kaynakları ve Hacim

| Veri Kaynağı | Format / Katmanlar | Kapsam / Boyut | Açıklama |
| :--- | :--- | :--- | :--- |
| **1/1000 Halihazır DGN Altlıkları** | DGN v8 (`Yol_Sose`, `Yol_Kaldirim_kenari_bordurtasi`, `Y_Kot_Noktasi`, `Y_Cadde_Yol`) | 15.522 Pafta (2017) | 3B çizgiler, yükseklik kotları, bordür ve platform sınırları. |
| **OSM Yol Ağı Topolojisi** | GeoJSONL / OSM pbf (`highway=*`) | ~125 MB / ~88.000 düğüm | Yol hiyerarşisi, kavşak açıları, çıkmaz sokaklar (cul-de-sac). |
| **İBB Trafik Hız ve Hacim Verisi** | JSON / Geohash (`AVERAGE_SPEED`, `NUMBER_OF_VEHICLES`) | 552 MB / 2.400 sensör | 740+ zaman dilimi medyan hız, pik saat hızı ve araç hacmi. |
| **İETT Durak & İlçe Referansı** | CSV / TM30 (`durak_los_master.csv`) | 15.941 Durak / 39 İlçe | Noktasal koordinatların ilçe ve mahalleye mekansal atanması (KD-Tree). |

---

## 2. Geometrik Kusur Çıkarım Algoritmaları (`geom_lib.py`)

### 2.1. Boyuna Eğim ($g$) ve Düşey Eğim Kırılması ($\Delta$)
- Yol eksen çizgileri 5 metre aralıklarla yeniden örneklenir ($s$).
- Sayısal kotlardan Z profili çıkarılır ve 3'lü medyan filtre ile gürültüler temizlenir.
- Boyuna eğim türevi hesaplanır:
  $$g = \frac{dZ}{ds} \times 100 \quad [\%]$$
- **Eşik Değerler:** $g \ge 8\%$ (Yüksek Eğim), $g \ge 12\%$ (Aşırı Eğim), $g \ge 16\%$ (Kritik Eğim).
- Düşey eğim kırılma farkı (Tepe ve Çukur Kurplar):
  $$\Delta = |g_{i+1} - g_i| \quad [\%]$$
- **Eşik Değer:** $\Delta \ge 6\%$ (Görüş mesafesini sıfırlayan tepe kırılması veya alt vurma riski).

### 2.2. Yatay Kurp Yarıçapı ($R$)
- 10 metre aralıklarla örneklenen yol ekseninde ardışık teğet vektörleri $\vec{v}_1, \vec{v}_2$ arasındaki sapma açısı ($\theta$) hesaplanır:
  $$d\theta = \arctan2(\vec{v}_1 \times \vec{v}_2, \vec{v}_1 \cdot \vec{v}_2)$$
- Kurp yarıçapı:
  $$R = \frac{ds}{|d\theta|} \quad [m]$$
- **Eşik Değerler:** $R \le 75\text{ m}$ (Dar Kurp), $R \le 35\text{ m}$ (Çok Keskin Kurp), $R \le 15\text{ m}$ (Kritik Saç Tokası Viraj).

### 2.3. Net Enkesit Genişliği ve Şişe Boyunları ($W$)
- Her yol çizgisi üzerinde normal doğrultusunda $\vec{n} = (-t_y, t_x)$ karşı yol/bordür sınırına olan mesafe KD-Tree ile aranır:
  $$W = w_{\text{sağ}} + w_{\text{sol}} \quad [m]$$
- **Eşik Değerler:** $W \le 5.5\text{ m}$ (Dar Kesit), $W \le 3.5\text{ m}$ (Kritik Şişe Boynu / Acil Araç Geçemez).

### 2.4. Kavşak Katılım Açıları ($\theta_{\text{kavsak}}$)
- Düğüm noktalarında bağlanan yol vektörleri arasındaki dar açı:
  $$\theta = \arccos\left(\frac{\vec{u} \cdot \vec{v}}{\|\vec{u}\| \|\vec{v}\|}\right)$$
- **Eşik Değer:** $\theta \le 45^\circ$ (Sürücü boyun çevirme açısının ötesinde kör nokta ve açılı çarpışma riski).

---

## 3. Yol Güvenliği Risk Skoru (YGE) Formülasyonu

AASHTO ve KGM standartlarına göre her kusur noktası 0-100 arasında normalize edilmiş risk puanı alır:

$$\text{Risk Skoru} = S_{\text{geometri}} + S_{\text{hız}} + S_{\text{hacim}} + S_{\text{fonksiyon}}$$

1. **Geometri Taban Puanı ($S_{\text{geometri}}$):**
   - Eğim $\ge 16\%$: 55 puan; $12-16\%$: 42 puan; $8-12\%$: 32 puan.
   - Kurp $R \le 15\text{ m}$: 58 puan; $15-30\text{ m}$: 45 puan; $30-50\text{ m}$: 32 puan.
   - Genişlik $W \le 3.2\text{ m}$: 52 puan; $3.2-4.0\text{ m}$: 40 puan; $4.0-5.0\text{ m}$: 28 puan.
   - Kavşak Açısı $\theta \le 25^\circ$: 52 puan; $25-35^\circ$: 40 puan.
2. **Hız Çarpanı ($S_{\text{hız}}$):**
   - Keskin virajda veya eğim kırılmasında medyan hız $> 50\text{ km/s}$ ise $+20$ ile $+25$ puan.
3. **Trafik Hacmi Çarpanı ($S_{\text{hacim}}$):**
   - Şişe boynunda (dar kesitte) araç hacmi $> 80\text{ araç/ölçüm}$ ise $+20$ ile $+25$ puan.
4. **Sınıflandırma:**
   - **$\ge 75$ Puan:** Kritik Kara Nokta (Blackspot)
   - **$55 - 74$ Puan:** Yüksek Riskli Bölge
   - **$35 - 54$ Puan:** Orta Seviye Risk
   - **$< 35$ Puan:** Düşük Seviye Risk

---

## 4. Çıktı Dosyaları ve Rapor Envanteri

1. **Word Raporu:**
   - `Istanbul_Geneli_Yol_Guvenligi_ve_Geometrik_Kusurlar_Raporu.docx` (Masaüstü ve `work/` dizininde).
   - 6 Bölüm, kurumsal mizanpaj, 5 adet yüksek çözünürlüklü grafik, 39 ilçe tam tablosu ve eylem planı.
2. **Excel Çalışma Kitabı:**
   - `Istanbul_Yol_Guvenligi_ve_Kara_Noktalar_Raporu.xlsx` (Masaüstü ve `work/` dizininde).
   - 7 Sayfa: `Yonetici_Ozeti`, `Ilce_Dagilimi`, `Top1000_Kritik_Kara_Nokta`, `Asiri_Egimli_Yollar`, `Keskin_Virajlar`, `Dar_Bogazlar_Sise_Boynu`, `Dar_Acili_Kavsaklar`.
3. **Analitik Grafikler (`rapor_gorselleri/`):**
   - `01_kusur_turleri_dagilimi.png`: Kusur türü pasta/donut grafiği.
   - `02_en_riskli_15_ilce.png`: En çok kara noktaya sahip 15 ilçe sıralaması.
   - `03_risk_skoru_ve_seviyeleri.png`: Risk skoru histogramı ve kategorileri.
   - `04_hiz_vs_geometri_matrisi.png`: Hız - Eğim ve Hız - Kurp risk saçılımı.
   - `05_ilce_kusur_kompozisyonu.png`: İlçelerin kusur bileşenleri yığılmış çubuk grafiği.
4. **Ham ve Kümelenmiş Veri Kümeleri (`work/`):**
   - `Istanbul_Yol_Guvenligi_Tum_Kusurlar.csv`: 1.100.491 tekil tehlike noktası.
   - `Istanbul_Kara_Noktalar_Oncelikli.csv`: 558.139 adet yüksek ve kritik riskli nokta.
   - `Ilce_Bazli_Yol_Guvenligi_Ozeti.csv`: 39 ilçe konsolide özet tablosu.
