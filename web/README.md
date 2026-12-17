# Web Paneli

Tespit edilen yol hasarlarını harita üzerinde izlemek, yeni görüntü yüklemek ve onarım
önceliklerini raporlamak için tarayıcı arayüzü. Sade HTML + CSS + JavaScript
(ES modülleri); derleme adımı yok. Harita için [Leaflet](https://leafletjs.com) ve
OpenStreetMap kullanılır (internet bağlantısı gerekir, API anahtarı gerekmez).
Görsel kararlar kök dizindeki `DESIGN.md` dosyasında.

## Çalıştırma

Backend'in FastAPI servisi (ROADMAP PR 16) hazır olana kadar geliştirme sunucusunu
kullanın:

```bash
pip install -r requirements.txt          # proje kökünde
python web/gelistirme_sunucusu.py        # http://127.0.0.1:8000
```

| Seçenek | Açıklama |
|---|---|
| `--port 8080` | Farklı port |
| `--sifirla` | Tüm kayıtları ve yüklenen görüntüleri silip boş başlar |

Geliştirme sunucusu yalnızca standart kütüphaneyi kullanır. Verileri projenin kendi
SQLite katmanında (`yolhasar.storage`) `web/.gelistirme/` altında tutar. Yüklenen
görüntülerde eğitilmiş YOLOv8 modeliyle tespit yapar; bunun için `ultralytics`
kurulu olmalıdır (`pip install -e .[ml]`, GPU için önce CUDA'lı PyTorch).

## Sayfalar

| Sayfa | İçerik |
|---|---|
| `index.html` | Hasar haritası: şiddete göre renklenen işaretler, tür/şiddet filtreleri, arama, puana veya tarihe göre liste |
| `yukle.html` | Sürükle-bırak çoklu yükleme, konum: EXIF, haritadan seçim veya cihaz konumu |
| `rapor.html?id=N` | İşaretli görüntü (kutular `<canvas>` üzerine çizilir; satırın üzerine gelince kutu vurgulanır), tespit tablosu, mini harita, silme |
| `oncelik.html` | Onarım öncelik listesi: konuma göre birleştirme, öncelik filtresi, CSV indirme, yazdırarak PDF (A4 yatay) |

## Backend ile bağlantı

Panel yalnızca [API_SOZLESMESI.md](API_SOZLESMESI.md) dosyasındaki uç noktaları
kullanır. FastAPI bu sözleşmeye uyup `web/` klasörünü kökten statik olarak sunduğunda
(`app.mount("/", StaticFiles(directory="web", html=True))`) panel değişiklik
gerektirmeden çalışır; geliştirme sunucusu da silinebilir.

API farklı bir adreste çalışacaksa her sayfada `ortak.js`'ten önce şu tanımlanabilir
(backend'in CORS izni vermesi gerekir):

```html
<script>window.YOLHASAR_API = "http://127.0.0.1:8000";</script>
```

## Dosyalar

```
web/
├── index.html, yukle.html, rapor.html, oncelik.html
├── static/css/stil.css          # tüm stiller (yazdırma stilleri dahil)
├── static/img/ikonlar.svg       # Tabler Icons sprite'ı (MIT)
├── static/img/logo.svg          # logo ve favicon
├── static/js/ortak.js           # API istemcisi, sabitler, biçimlendirme, güvenli HTML şablonu
├── static/js/kutular.js         # görüntü + tespit kutularını canvas'a çizme
├── static/js/tespit_gorunumu.js # görüntü + tespit tablosu bileşeni
├── static/js/harita.js, yukle.js, rapor.js, oncelik.js
├── API_SOZLESMESI.md
└── gelistirme_sunucusu.py
```

## Üçüncü taraf varlıklar

| Varlık | Lisans | Nereden |
|---|---|---|
| Leaflet 1.9.4 | BSD-2-Clause | unpkg CDN |
| OpenStreetMap harita karoları | ODbL (atıf haritada) | tile.openstreetmap.org |
| Nunito yazı tipi | SIL OFL 1.1 | Google Fonts |
| Tabler Icons (38 ikon) | MIT | `static/img/ikonlar.svg` |

OpenStreetMap'in karo sunucusu yoğun kullanım için tasarlanmamıştır; belediye ölçeğinde
canlıya alırken kendi karo sunucusu ya da ücretli bir sağlayıcı kullanılmalıdır.
