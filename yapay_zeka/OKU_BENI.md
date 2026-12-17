# Yol Hasarı Tespiti — YOLOv8 + Görüntü İşleme

Projenin model ve görüntü işleme kısmı bu klasörde. Web tarafı sadece `tespit.py` içindeki
`HasarTespitci` sınıfını kullanır.

## Veri seti: RDD2022

- **Kaynak:** [RDD2022 — sekilab/RoadDamageDetector](https://github.com/sekilab/RoadDamageDetector)
  (CRDDC'2022 yarışması, 6 ülkeden 47 bin yol fotoğrafı). **Lisans:** CC BY-SA 4.0. Raporda
  atıf yapılmalı: Arya ve ark., *RDD2022: A multi-national image dataset for automatic road damage detection*, Geoscience Data Journal, 2024.
- **Kullanılan ülkeler:** Czech, India, United_States, Japan. Norway 9.9 GB ve görüntüleri çok büyük
  olduğu için alınmadı.
- **Sınıflar:**

| Kod | Türkçe | Ciddiyet ağırlığı |
|-----|--------|------|
| D00 | Boyuna çatlak | 1 |
| D10 | Enine çatlak | 1 |
| D20 | Timsah sırtı çatlak | 2 |
| D40 | Çukur | 3 |

- **Hazırlanan set** (`veri/yolo/istatistik.json`): ülke bazında %85 eğitim / %15 doğrulama.
  Hasarsız görüntüler, hasarlıların %15'i kadar "arka plan" örneği olarak eklendi.

| | Görüntü | D00 | D10 | D20 | D40 |
|---|---|---|---|---|---|
| Eğitim | 16.003 | 11.362 | 6.560 | 7.757 | 4.917 |
| Doğrulama | 2.825 | 1.980 | 1.181 | 1.457 | 845 |

> HAM10000 bir **cilt lezyonu** (dermatoskopi) veri seti, yol görüntüsü içermiyor. Bu projede kullanılamaz.

## Bu bilgisayarda karşılaşılan sorunlar (RTX 3050 Laptop, 4 GB)

| Belirti | Sebep | Çözüm (koda eklendi) |
|---|---|---|
| `CUDA error: resource already mapped` | Windows'ta DataLoader `pin_memory` | `egit.py` → `pin_memory_kapat()` |
| `Unable to allocate 1.17 MiB` | Her worker torch'u yeniden yükler, sanal bellek (commit) biter | `--workers 2` (varsayılan) |
| `CUDA out of memory` (2. epoch başında) | batch 16 sınırda; Windows uygulamaları da ~0.9 GB VRAM kullanıyor | batch 8 (varsayılan) |
| Eğitim donup sonra çöktü, `last.pt` 0 bayt | Ekran kapanınca laptop Modern Standby'a girdi, ~2 saat sonra Windows süreci dondurdu | `--yeniden-dene`: eğitim süresince prizdeki ekran/uyku zaman aşımı 0, bitince eski değer (10 dk). Her 3 epoch'ta yedek; bozuk checkpoint'te en yeni sağlam yedekten devam |
| `Couldn't open shared file mapping ... error code 1455` | Sayfa dosyası (pagefile) yetmedi: worker'lar + açık uygulamalar commit sınırını aştı | Eğitim sırasında tarayıcı/oyun vb. kapatın; gerekirse `--workers 1` |
| Sunucu ülke zip'lerinde `Access Denied` | S3 linkleri kapanmış | `veri_indir.py` FigShare'den HTTP Range ile çeker |

## Sonuçlar (`modeller/yolov8s_rdd2_best.pt`, 22 MB)

YOLOv8s, COCO ağırlıklarından transfer öğrenme; 15 + 35 = 50 epoch (batch 8, 640 px).
Doğrulama seti: 2.825 görüntü, 5.463 hasar kutusu. Ayrıntı: `degerlendirme/metrikler.json`.

| Sınıf | Precision | Recall | mAP50 | mAP50-95 |
|---|---|---|---|---|
| D00 Boyuna çatlak | 0.600 | 0.618 | 0.625 | 0.352 |
| D10 Enine çatlak | 0.587 | 0.535 | 0.560 | 0.260 |
| D20 Timsah sırtı çatlak | 0.650 | 0.618 | 0.660 | 0.348 |
| D40 Çukur | 0.598 | 0.446 | 0.498 | 0.205 |
| **Genel** | **0.609** | **0.554** | **0.586** | **0.291** |

Gelişim (mAP50): 15. epoch 0.491 → 26. epoch 0.577 → son 0.586.
Hız (RTX 3050 Laptop): ~11 ms/görüntü. Gerçek/tahmin karşılaştırması: `degerlendirme/karsilastirma.jpg`,
eğitim grafikleri: `calismalar/yolov8s_rdd2/results.png`.

## Kurulum (bir kere)

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
```

## Adımlar

```powershell
python veri_indir.py            # 13 GB'lık arşivden sadece 4 ülkeyi çeker (~2.3 GB)
python veri_hazirla.py          # XML -> YOLO, train/val ayrımı, veri/yolo/data.yaml
python egit.py --deneme         # 1 epoch hızlı kontrol
python egit.py --yeniden-dene 5 # asıl eğitim, ~7.5 dk/epoch, çökerse kendisi devam eder
python degerlendir.py           # degerlendirme/ -> metrikler.json, örnek tahminler
python tespit.py --kaynak foto.jpg      # sonuclar/ altına çizilmiş görüntü + JSON
```

Eğitim elle durdurulursa: `python egit.py --devam calismalar/yolov8s_rdd/weights/last.pt`

## Dosyalar

| Dosya | Görevi |
|-------|--------|
| `ayarlar.py` | Tüm sabitler: klasörler, sınıflar, renkler, eğitim varsayılanları |
| `veri_indir.py` | HTTP Range ile 13 GB'lık zip'ten sadece seçilen ülkeleri indirir |
| `veri_hazirla.py` | Pascal VOC XML → YOLO txt, ülke bazında %85/%15 ayrım, `istatistik.json` |
| `egit.py` | YOLOv8 eğitimi (4 GB VRAM: batch 8, AMP açık, 2 worker) |
| `goruntu_isleme.py` | CLAHE kontrast iyileştirme, bilateral filtre, Türkçe etiketli kutu çizimi, hasar puanı, video kareleri |
| `tespit.py` | `HasarTespitci` sınıfı + komut satırı (görüntü / klasör / video) |
| `degerlendir.py` | Doğrulama metrikleri (sınıf bazında), örnek tahminler, gerçek/tahmin karşılaştırması |
| `uyanik_tut.py` | Eğitim boyunca Windows'un uyumasını engeller (güç ayarına dokunmaz) |
| `roboflow_ekle.py` | (İsteğe bağlı) Roboflow'dan ek veri indirip sınıfları eşleyerek sete ekler |

## Web ekibi için kullanım

```python
from tespit import HasarTespitci
tespitci = HasarTespitci()                  # modeller/ içindeki en yeni .pt
sonuc = tespitci.tespit_et("yol.jpg")       # yol, ya da numpy görüntü (BGR)
```

Dönen sözlük (JSON'a doğrudan çevrilir):

```json
{
  "kaynak": "yol.jpg", "genislik": 600, "yukseklik": 600, "model": "yolov8s_rdd_best.pt",
  "tespitler": [
    {"sinif": "D40", "ad": "Çukur", "guven": 0.81, "kutu": [213.0, 409.0, 274.0, 441.0]}
  ],
  "hasar": {"puan": 17.9, "seviye": "hafif",
            "sinif_sayilari": {"D00": 0, "D10": 0, "D20": 0, "D40": 1}}
}
```

`kutu` = [x1, y1, x2, y2] piksel. **Hasar puanı** (0–100) = Σ ağırlık × güven × √(kutu alanı / görüntü alanı) × 100.
Seviyeler: 0 → hasarsız, <20 → hafif, <50 → orta, ≥50 → ağır.

## Ana pakete entegrasyon (`yolhasar.ml`)

Eğitilmiş model ana pakette `yolhasar.ml.YoloTespitci` ile kullanılır. Tahminler
projenin ortak `yolhasar.models.Rapor` nesnesine çevrilir. Böylece YOLO sonuçları
klasik yöntemle aynı şiddet puanlamasından geçer, aynı SQLite tablolarına yazılır,
web panelinde ve onarım öncelik raporunda aynı biçimde görünür.

```bash
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126   # GPU
pip install -e ".[ml]"                                                             # ultralytics
```

```python
from yolhasar.ml import YoloTespitci, yolo_kullanilabilir
from yolhasar.preprocessing import yukle

tespitci = YoloTespitci()                        # yapay_zeka/modeller/yolov8s_rdd2_best.pt
rapor = tespitci.tespit(yukle("yol.jpg"), "yol.jpg")
print(rapor.json())                              # tür, kutu, güven, puan, şiddet
```

- Model yolu `YOLHASAR_MODEL` ortam değişkeniyle değiştirilebilir.
- Sınıflar modelin kendi `names` alanından eşlenir (farklı sırayla eğitilen model de çalışır).
- Karanlık görüntülerde (`ortalama parlaklık < 90`) eğitimdeki gibi CLAHE uygulanır.
- Komut satırı: `python -m yolhasar.cli yol.jpg --yontem yolo [--guven 0.25] [--model x.pt]`
- Web paneli `yolhasar.ml` ve `ultralytics` kuruluysa YOLO seçeneğini kendiliğinden açar.

## Klasik yöntem ile karşılaştırma (`karsilastir.py`)

Aynı etiketli görüntülerde klasik görüntü işleme (`yolhasar.classical`) ile YOLOv8
karşılaştırılır. Tahminler gerçek kutularla IoU ≥ 0.5'te eşleştirilir; sınıf bazında ve
sınıftan bağımsız precision / recall / F1, görüntü düzeyinde "hasar var mı" doğruluğu ve
görüntü başına süre ölçülür.

```powershell
python karsilastir.py                          # veri/yolo doğrulama seti (2.825 görüntü)
python karsilastir.py --veri klasor/ --sinir 50  # jpg + Pascal VOC xml klasörü
```

Çıktılar: `degerlendirme/karsilastirma/sonuc.json`, `sonuc.md` ve `ornekler/`
(gerçek | klasik | YOLO yan yana).

**İlk sonuç:** doğrulama setinden 20 görüntü (10 Czech + 10 India, modelin eğitimde
görmediği), RTX 3050:

| Yöntem | TP | FP | FN | Precision | Recall | F1 | ms/görüntü |
|---|---|---|---|---|---|---|---|
| Klasik | 0 | 205 | 46 | 0.000 | 0.000 | 0.000 | 7.9 |
| YOLOv8 | 18 | 4 | 28 | 0.818 | 0.391 | 0.529 | 16.6 |

- **Klasik yöntem kullanılabilir değil:** ağaç, gökyüzü, tabela ve araçları hasar olarak
  işaretliyor; düz gri bir görüntüde bile tüm kareyi kaplayan bir kutu üretiyor ve
  güveni her zaman 0.5. Hiçbir gerçek hasarla IoU ≥ 0.5'te eşleşmedi. Yine de
  karşılaştırma için temel çizgi (baseline) olarak tutuldu; düzeltmesi backend tarafında.
- **YOLOv8 temkinli:** tahminlerinin çoğu doğru (precision yüksek) ama hasarların bir
  kısmını kaçırıyor; genel doğrulama setindeki recall 0.554 ile uyumlu.
- **Eğitimde olmayan ülkeler** (Norway, China_MotorBike; 12 görüntü) recall 0.05'e
  düşüyor. Norveç görüntüleri ~4000 px genişliğinde, 640 px'e küçültülünce ince çatlaklar
  kayboluyor. Türkiye yollarında kullanmadan önce yerel veriyle ince ayar gerekir.
- 20 görüntü küçük bir örnek; kesin tablo için tüm doğrulama setiyle
  `python karsilastir.py` çalıştırılmalı.

## Ek veri: Roboflow

Roboflow API anahtarı ister (ücretsiz hesap). Ayrıntılar `roboflow_ekle.py` başında.
