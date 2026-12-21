# Yol Haritası

Proje 5 faz ve 20 PR'a bölünmüştür; tüm fazlar tamamlandı. Her PR kendi başına çalışabilen, test
edilebilen ve `main` dalına birleştirilebilen küçük bir iş paketidir.

## Mimari

```
Yol_Hasar_Tespit_Sistemi/
├── src/yolhasar/
│   ├── models.py          # Veri modelleri: hasar türü, kutu, konum, tespit, rapor
│   ├── preprocessing.py   # Görüntü ön işleme (OpenCV)
│   ├── ml/                # YOLOv8 eğitim / çıkarım               (Faz 3)
│   ├── hat.py             # Görüntü → rapor tespit hattı (YOLOv8)
│   ├── gps.py             # EXIF'ten GPS okuma                    (Faz 4)
│   ├── video.py           # Videodan kare örnekleme               (Faz 4)
│   ├── storage/           # SQLite kayıt katmanı                  (Faz 4)
│   ├── api/               # FastAPI REST servisi                  (Faz 4)
│   └── cli.py             # Komut satırı aracı                    (Faz 2)
├── web/                   # Harita tabanlı izleme paneli          (Faz 5)
├── tests/                 # pytest testleri
└── data/                  # Veri seti (git'e eklenmez)
```

**Teknolojiler:** Python 3.10+, OpenCV, NumPy, Ultralytics YOLOv8, FastAPI,
SQLite, Leaflet.js, pytest.

**Yaklaşım:** Önce klasik görüntü işleme (kenar tespiti, eşikleme, kontur
analizi) ile çalışan bir temel (baseline) sistem kurulur. Ardından derin
öğrenme modeli (YOLOv8) eğitilir ve iki yöntem doğruluk/hız açısından
karşılaştırılır.

> **Güncelleme:** Karşılaştırmada (PR 13) klasik yöntem F1 0.000, YOLOv8 F1 0.639
> çıktı. Klasik yöntem kullanılabilir olmadığı için koddan kaldırıldı; sistem yalnızca
> YOLOv8 kullanır. Faz 2 bu nedenle kapatıldı, karşılaştırma sonuçları
> `yapay_zeka/degerlendirme/karsilastirma/` altında kayıt olarak duruyor.

## Hasar sınıfları (RDD2022 standardı)

| Kod  | Sınıf                     |
|------|---------------------------|
| D00  | Boyuna çatlak             |
| D10  | Enine çatlak              |
| D20  | Timsah sırtı (ağ) çatlak  |
| D40  | Çukur                     |

## Fazlar ve PR'lar

### Faz 1 — Temel altyapı
- [x] **PR 1** — Proje iskeleti: paket yapısı, `pyproject.toml`, pytest, ruff
- [x] **PR 2** — Veri modelleri: hasar türü, sınırlayıcı kutu, GPS konumu, şiddet puanlama, JSON rapor
- [x] **PR 3** — Görüntü ön işleme: gri tonlama, yeniden boyutlandırma, Gauss bulanıklaştırma, CLAHE

### Faz 2 — Klasik görüntü işleme ile temel tespit (kaldırıldı)
- [x] ~~**PR 4** — Kenar çıkarımı (Canny/Sobel) ve adaptif eşikleme~~ (kaldırıldı)
- [x] ~~**PR 5** — Morfolojik işlemlerle gürültü temizleme~~ (kaldırıldı)
- [x] ~~**PR 6** — Kontur analizi ve kural tabanlı sınıflandırma (çatlak / çukur)~~ (kaldırıldı)
- [x] **PR 7** — Komut satırı aracı: JSON rapor, işaretlenmiş görüntü, `--kaydet` ile SQLite (YOLOv8)

### Faz 3 — Derin öğrenme
- [x] **PR 8** — RDD2022 veri setinin YOLO formatına dönüştürülmesi
- [x] **PR 9** — Veri artırma ve eğitim/doğrulama/test ayrımı
- [x] **PR 10** — YOLOv8 eğitimi
- [x] **PR 11** — Değerlendirme: mAP@0.5, sınıf bazlı precision/recall
- [x] **PR 12** — Çıkarım (inference) modülü ve tespit hattına entegrasyon
- [x] **PR 13** — Klasik yöntem ile YOLO karşılaştırması (doğruluk ve hız)

### Faz 4 — Konum ve veri katmanı
- [x] **PR 14** — EXIF'ten GPS okuma, videodan kare örnekleme ve bulanık kare eleme
- [x] **PR 15** — SQLite kayıt katmanı
- [x] **PR 16** — REST API (FastAPI): görüntü yükleme, sonuç sorgulama, öncelik listesi/CSV, panelin sunulması

### Faz 5 — Arayüz ve dağıtım
- [x] **PR 17** — Web paneli: hasarların harita üzerinde gösterimi (Leaflet)
- [x] **PR 18** — Onarım önceliklendirme raporu (CSV/PDF)
- [x] **PR 19** — Docker ile dağıtım
- [x] **PR 20** — Uçtan uca testler ve son dokümantasyon
