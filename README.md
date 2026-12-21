# Yol Hasar Tespit Sistemi

Yol fotoğraflarından ve araç kamerası videolarından çukur ve çatlakları YOLOv8 ile
otomatik tespit eden, her hasara 0–100 arası şiddet puanı veren, sonuçları konumuyla
kaydedip harita üzerinde gösteren ve belediyeler için onarım öncelik listesi üreten sistem.

![Model değerlendirmesi](yapay_zeka/degerlendirme/karsilastirma.jpg)

## Ne yapar?

1. **Tespit:** Görüntü ya da videodan seçilen kareler, RDD2022 veri setiyle eğitilmiş
   YOLOv8s modeline verilir. Dört hasar türü tanınır: boyuna çatlak (D00), enine çatlak
   (D10), timsah sırtı çatlak (D20), çukur (D40).
2. **Puanlama:** Her tespit; hasar türünün riski, görüntüde kapladığı alan ve modelin
   güveniyle 0–100 arası puanlanır ve düşük / orta / yüksek / kritik olarak sınıflanır.
3. **Konum ve kayıt:** Konum fotoğrafın EXIF GPS bilgisinden ya da elle alınır; rapor
   SQLite veritabanına yazılır.
4. **Panel:** Web panelinde hasarlar haritada şiddetine göre renklenir; yeni görüntü
   yüklenebilir, her raporun tespitleri görüntü üzerinde incelenebilir.
5. **Onarım önceliği:** Birbirine 25 m'den yakın raporlar tek noktada birleştirilir,
   öncelik puanına göre sıralanır (acil / yüksek / orta / düşük); CSV veya PDF alınır.

## Sonuçlar

| | Precision | Recall | mAP50 |
|---|---|---|---|
| YOLOv8s (doğrulama seti, 2.825 görüntü) | 0.609 | 0.554 | **0.586** |

Klasik görüntü işleme yöntemi (kenar tespiti + kontur analizi) aynı test görüntülerinde
F1 0.000, YOLOv8 F1 0.639 verdi; klasik yöntem bu yüzden sistemden çıkarıldı. Eğitim,
değerlendirme ve deneylerin ayrıntısı: [yapay_zeka/OKU_BENI.md](yapay_zeka/OKU_BENI.md).

## Hızlı başlangıç

### Docker ile (önerilen)

```bash
docker compose up --build        # http://localhost:8000
```

İmaj PyTorch'un CPU sürümünü ve eğitilmiş modeli içerir; GPU gerekmez. Veritabanı ve
yüklenen görüntüler `yolhasar-veri` biriminde kalır. Sıfırlamak için `docker compose down -v`.

### Yerel kurulum

Gereksinimler: Python 3.10+

```bash
git clone https://github.com/sinemcagman/Yol_Hasar_Tespit_Sistemi.git
cd Yol_Hasar_Tespit_Sistemi
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -e .[ml,dev]         # GPU için önce CUDA'lı PyTorch kurun
python -m yolhasar.api           # panel: http://127.0.0.1:8000   API belgeleri: /docs
```

## Kullanım

**Web paneli:** `http://127.0.0.1:8000` adresinde hasar haritası, görüntü yükleme, rapor
detayı ve onarım önceliği sayfaları bulunur. Ayrıntı: [web/README.md](web/README.md).

**Komut satırı:**

```bash
python -m yolhasar.cli yol.jpg --kaydet                 # ciktilar/sonuc.png + rapor.json, veritabanına kayıt
python -m yolhasar.cli yol.jpg --guven 0.4 --tta-yok    # daha yüksek eşik, daha hızlı
python -m yolhasar.cli yol.mp4 --aralik 1 --enlem 39.92 --boylam 32.85 --kaydet   # video
```

CLI ile kaydedilen raporlar da panelde görünür (aynı veritabanı).

**REST API** (sözleşme: [web/API_SOZLESMESI.md](web/API_SOZLESMESI.md)):

| Uç nokta | Açıklama |
|---|---|
| `GET /api/saglik` | Sunucu ve model durumu |
| `POST /api/tespit` | Görüntü yükle (`dosya`, isteğe bağlı `enlem`/`boylam`), tespit et, kaydet |
| `GET /api/raporlar` | Tüm raporlar |
| `GET /api/raporlar/{id}` | Rapor ve tespitleri |
| `GET /api/raporlar/{id}/goruntu` | Orijinal görüntü |
| `DELETE /api/raporlar/{id}` | Raporu sil |
| `GET /api/oncelik`, `/api/oncelik.csv` | Onarım öncelik listesi (`birlestirme_m` 0–500) |

| Ortam değişkeni | Varsayılan | Açıklama |
|---|---|---|
| `YOLHASAR_VERI` | `veritabani/` | SQLite dosyası ve yüklenen görüntüler |
| `YOLHASAR_MODEL` | `yapay_zeka/modeller/yolov8s_rdd2_best.pt` | Kullanılacak model |
| `YOLHASAR_CORS` | (kapalı) | Panel başka adresten sunulacaksa izinli kökenler |

## Mimari

```
görüntü / video
      │  yolhasar.video      kare örnekleme, bulanık kare eleme
      ▼
yolhasar.hat ──► yolhasar.ml (YOLOv8) ──► yolhasar.models (puan, şiddet, rapor)
      │                                         │
      │  yolhasar.gps (EXIF konum)              ▼
      └──────────────────────────────► yolhasar.storage (SQLite)
                                                │
                     yolhasar.oncelik ◄─────────┤
                                                ▼
                               yolhasar.api (FastAPI) ──► web/ (harita paneli)
```

```
src/yolhasar/
├── models.py         veri modelleri, şiddet puanlama, JSON rapor
├── preprocessing.py  görüntü okuma, boyutlandırma, CLAHE, Gauss
├── ml/               YOLOv8 çıkarımı, çizim, yöntem karşılaştırma
├── hat.py            görüntü → rapor tespit hattı
├── video.py          videodan kare örnekleme ve tespit
├── gps.py            EXIF GPS okuma
├── oncelik.py        konuma göre birleştirme, onarım önceliği, CSV/PDF
├── storage/          SQLite kayıt katmanı
├── api/              FastAPI uygulaması
└── cli.py            komut satırı
web/                  panel (HTML + CSS + JS, Leaflet)
yapay_zeka/           veri hazırlama, eğitim, değerlendirme, eğitilmiş model
tests/                birim, sözleşme ve uçtan uca testler
```

## Geliştirme

```bash
pytest            # 180 test; model kuruluysa gerçek YOLOv8 testi de koşar
ruff check .
```

Yol haritası ve iş paketleri: [ROADMAP.md](ROADMAP.md). Panel tasarım kararları:
[DESIGN.md](DESIGN.md), ürün bağlamı: [PRODUCT.md](PRODUCT.md).

## Lisans

Kod MIT lisanslıdır ([LICENSE](LICENSE)). Model, CC BY-SA 4.0 lisanslı RDD2022 veri
setiyle eğitilmiştir (Arya ve ark., *Geoscience Data Journal*, 2024).
