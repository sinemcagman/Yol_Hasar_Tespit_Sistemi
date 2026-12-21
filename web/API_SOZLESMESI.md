# Web Paneli — API Sözleşmesi

Web paneli (`web/`) yalnızca bu dosyada tanımlanan uç noktaları kullanır. Sözleşme
FastAPI ile `src/yolhasar/api/` altında uygulanır ve `tests/test_api.py` ile doğrulanır.
Çalışan sunucuda etkileşimli belgeler: `http://127.0.0.1:8000/docs`.

## Genel kurallar

- Tüm uç noktalar `/api` önekiyle başlar ve JSON döner (görüntü ve CSV hariç).
- Panel, statik dosyalarla **aynı kökten** sunulmayı bekler (`/` → `web/index.html`).
  Farklı bir adres kullanılacaksa sayfalarda `window.YOLHASAR_API = "http://..."`
  tanımlanabilir; bu durumda backend CORS izni vermelidir (`YOLHASAR_CORS` ortam
  değişkeni, virgülle ayrılmış kökenler).
- Hata durumunda uygun HTTP kodu (400, 404, 413, 415, 500, 503) ve şu gövde döner:

```json
{ "hata": "Kullanıcıya gösterilebilecek Türkçe açıklama" }
```

- Tarih alanları ISO 8601, saat dilimi bilgisiz yerel saat: `"2026-12-17T14:05:00"`.
- Hasar türü kodları `yolhasar.models.HasarTuru` değerleridir: `D00`, `D10`, `D20`, `D40`.
- Şiddet değerleri `yolhasar.models.Siddet` değerleridir: `dusuk`, `orta`, `yuksek`, `kritik`.
- Kutu koordinatları **orijinal görüntü** pikselindedir (sol üst köşe + boyut),
  `yolhasar.models.Kutu` ile aynı alan adları.

## Veri şekilleri

### RaporOzet

```json
{
  "id": 12,
  "dosya_adi": "IMG_2041.jpg",
  "goruntu_url": "/api/raporlar/12/goruntu",
  "genislik": 1920,
  "yukseklik": 1080,
  "konum": { "enlem": 39.9208, "boylam": 32.8541 },
  "olusturma_tarihi": "2026-12-17T14:05:00",
  "yontem": "yolo",
  "model": "yolov8s_rdd2_best.pt",
  "tespit_sayisi": 3,
  "tur_sayilari": { "D40": 1, "D00": 2 },
  "en_yuksek_siddet": "kritik",
  "en_yuksek_puan": 82.5
}
```

| Alan | Not |
|---|---|
| `konum` | GPS yoksa `null` |
| `yontem` | Tespit yöntemi; her zaman `"yolo"` (`raporlar.yontem` sütunu) |
| `model` | Tespiti yapan model dosyasının adı (`raporlar.model`); bilinmiyorsa `null` |
| `tur_sayilari` | Yalnızca görülen türler; tespit yoksa `{}` |
| `en_yuksek_siddet`, `en_yuksek_puan` | Tespit yoksa `null` |

### RaporDetay

`RaporOzet` alanlarının hepsi + `tespitler`. Tespitler puana göre azalan sıradadır.

```json
{
  "...": "RaporOzet alanları",
  "tespitler": [
    {
      "id": 31,
      "tur": "D40",
      "kutu": { "x": 812.0, "y": 604.5, "genislik": 220.0, "yukseklik": 140.0 },
      "guven": 0.87,
      "puan": 82.5,
      "siddet": "kritik"
    }
  ]
}
```

### OncelikSatiri

Onarım öncelik listesindeki bir satır (`yolhasar.oncelik.OncelikSatiri.sozluk()`).
Birbirine yakın (varsayılan 25 m) raporlar tek satırda birleştirilir.

```json
{
  "sira": 1,
  "rapor_idleri": [12, 15],
  "konum": { "enlem": 39.9208, "boylam": 32.8541 },
  "rapor_sayisi": 2,
  "tespit_sayisi": 4,
  "baskin_tur": "D40",
  "tur_sayilari": { "D40": 2, "D00": 2 },
  "en_yuksek_puan": 82.5,
  "en_yuksek_siddet": "kritik",
  "oncelik_puani": 90.75,
  "oncelik": "acil",
  "onerilen_sure": "24 saat",
  "son_tarih": "2026-12-17T14:05:00"
}
```

`oncelik`: `acil` (≥ 75), `yuksek` (≥ 50), `orta` (≥ 25), `dusuk`.

## Uç noktalar

### `GET /api/saglik`

Panel açılışta çağırır; hangi tespit yöntemlerinin kullanılabildiğini öğrenir.

```json
{ "durum": "ok", "yontemler": ["yolo"], "surum": "0.1.0" }
```

YOLO modeli veya `ultralytics` kurulu değilse `yontemler` boş liste olur; panel
yüklemeyi kapatıp uyarı gösterir.

> Sistem yalnızca YOLOv8 kullanır; klasik görüntü işleme yöntemi karşılaştırmada
> başarısız olduğu için kaldırıldı (bkz. `yapay_zeka/OKU_BENI.md` → karşılaştırma).
> Tespit için `yolhasar.hat.dosyadan_tespit` / `yolo_tespit` kullanılmalı; model bir kez
> `hat.tespitci_olustur()` ile yüklenip `tespitci=` parametresiyle verilmelidir.

### `GET /api/raporlar`

Tüm raporlar, en yeniden eskiye. Filtreleme panelde yapılır.

```json
{ "raporlar": [ RaporOzet, ... ], "toplam": 27 }
```

### `GET /api/raporlar/{id}`

`RaporDetay` döner. Yoksa `404`.

### `GET /api/raporlar/{id}/goruntu`

Orijinal (işaretlenmemiş) görüntünün baytları, doğru `Content-Type` ile.
Kutular panelde `<canvas>` üzerine çizilir.

### `DELETE /api/raporlar/{id}`

Raporu, tespitlerini ve görüntü dosyasını siler. Başarılıysa `204`, yoksa `404`.

### `POST /api/tespit`

`multipart/form-data`:

| Alan | Zorunlu | Açıklama |
|---|---|---|
| `dosya` | evet | JPEG/PNG/WebP görüntü, en fazla 20 MB |
| `enlem`, `boylam` | hayır | İkisi birlikte verilirse EXIF GPS yerine bu konum kullanılır |

Görüntü YOLOv8 ile işlenir, sonuç veritabanına kaydedilir ve `201` ile `RaporDetay`
döner. Model yüklü değilse `503`.
EXIF GPS de elle konum da yoksa `konum: null` olur.

### `GET /api/oncelik`

```json
{
  "olusturma_tarihi": "2026-12-17T14:10:00",
  "birlestirme_m": 25,
  "satirlar": [ OncelikSatiri, ... ]
}
```

Sorgu parametresi `birlestirme_m` (0–500, varsayılan 25) ile birleştirme mesafesi
değiştirilebilir; `0` birleştirmeyi kapatır.

### `GET /api/oncelik.csv`

Aynı listenin CSV hâli (`yolhasar.oncelik.csv_metni`): UTF-8 BOM, `;` ayraç, Excel'de
Türkçe karakterler doğru açılır. Yanıtta
`Content-Disposition: attachment; filename="onarim_oncelik_YYYYMMDD.csv"` olmalı.
`birlestirme_m` parametresini aynı şekilde kabul eder.
