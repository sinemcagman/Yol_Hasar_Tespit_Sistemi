# Web Paneli

Tespit edilen yol hasarlarını harita üzerinde izlemek, yeni görüntü yüklemek ve onarım
önceliklerini raporlamak için tarayıcı arayüzü. Sade HTML + CSS + JavaScript
(ES modülleri); derleme adımı yok. Harita için [Leaflet](https://leafletjs.com) ve
OpenStreetMap kullanılır (internet bağlantısı gerekir, API anahtarı gerekmez).
Görsel kararlar kök dizindeki `DESIGN.md` dosyasında.

## Çalıştırma

Panel, FastAPI uygulaması (`src/yolhasar/api/`) tarafından aynı kökten sunulur:

```bash
pip install -e .[ml]                     # proje kökünde (GPU için önce CUDA'lı PyTorch)
python -m yolhasar.api                   # http://127.0.0.1:8000
# ya da: uvicorn web.api:app
```

| Seçenek | Açıklama |
|---|---|
| `--port 8080` | Farklı port |
| `--host 0.0.0.0` | Ağdaki diğer cihazlardan erişim |
| `--sifirla` | Tüm kayıtları ve yüklenen görüntüleri silip boş başlar |
| `--yeniden-yukle` | Kod değişince sunucuyu yeniden başlatır (geliştirme) |

Veriler `veritabani/` klasöründe (`YOLHASAR_VERI` ile değiştirilebilir): SQLite dosyası
ve yüklenen görüntüler. CLI'nin `--kaydet` seçeneği de aynı veritabanına yazdığı için
komut satırından işlenen görüntüler de haritada görünür. `ultralytics` ya da model
dosyası yoksa panel açılır, yükleme sayfası uyarı gösterir.

## Sayfalar

| Sayfa | İçerik |
|---|---|
| `index.html` | Hasar haritası: şiddete göre renklenen işaretler, tür/şiddet filtreleri, arama, puana veya tarihe göre liste |
| `yukle.html` | Sürükle-bırak çoklu yükleme, konum: EXIF, haritadan seçim veya cihaz konumu |
| `rapor.html?id=N` | İşaretli görüntü (kutular `<canvas>` üzerine çizilir; satırın üzerine gelince kutu vurgulanır), tespit tablosu, mini harita, silme |
| `oncelik.html` | Onarım öncelik listesi: konuma göre birleştirme, öncelik filtresi, CSV indirme, yazdırarak PDF (A4 yatay) |

## Backend ile bağlantı

Panel yalnızca [API_SOZLESMESI.md](API_SOZLESMESI.md) dosyasındaki uç noktaları
kullanır. FastAPI yalnızca dört sayfayı ve `static/` klasörünü sunar; `web/` içindeki
`.py` ve `.md` dosyaları dışarı açılmaz.

API farklı bir adreste çalışacaksa her sayfada `ortak.js`'ten önce şu tanımlanabilir
(sunucuda `YOLHASAR_CORS="http://panel-adresi"` tanımlanmalıdır):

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
└── api.py                       # uvicorn web.api:app giriş noktası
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
