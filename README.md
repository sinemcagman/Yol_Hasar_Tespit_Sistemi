# Yol Hasar Tespit Sistemi

Yol yüzeyindeki hasarları (çukur, boyuna/enine çatlak, timsah sırtı çatlak)
görüntülerden otomatik olarak tespit eden, şiddetini puanlayan ve konum bazlı
raporlayan bir sistem.

> Proje geliştirme aşamasındadır. Ayrıntılı plan için [ROADMAP.md](ROADMAP.md) dosyasına bakınız.

## Kurulum

Gereksinimler: Python 3.10+

```bash
git clone https://github.com/sinemcagman/Yol_Hasar_Tespit_Sistemi.git
cd Yol_Hasar_Tespit_Sistemi
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Docker ile çalıştırma

```bash
docker compose up --build        # http://localhost:8000
```

İmaj PyTorch'un CPU sürümünü ve eğitilmiş modeli içerir; GPU gerekmez. Veritabanı ve
yüklenen görüntüler `yolhasar-veri` biriminde tutulur, konteyner silinse de kaybolmaz.
Tüm kayıtları sıfırlamak için: `docker compose down -v`.

## Geliştirme

```bash
pytest            # testler
ruff check .      # kod stili / statik analiz
```

## Şu anki durum

- [x] Veri modelleri (`yolhasar.models`)
- [x] Görüntü ön işleme (`yolhasar.preprocessing`)
- [x] YOLOv8 modeli (RDD2022, mAP50 0.586) ve ana pakete entegrasyon (`yapay_zeka/`, `yolhasar.ml`)
- [x] Web paneli: hasar haritası, görüntü yükleme, rapor detayı (`web/`)
- [x] Onarım öncelik raporu: konuma göre birleştirme, CSV ve PDF (`yolhasar.oncelik`)
- [x] Tespit hattı, EXIF GPS okuma ve SQLite kaydı (`yolhasar.hat`, `yolhasar.gps`, `yolhasar.storage`)
- [x] REST API (FastAPI) ve web panelinin sunulması (`yolhasar.api`)
- [x] Videodan kare örnekleme ve bulanık kare eleme (`yolhasar.video`)
- [x] Docker ile dağıtım (`Dockerfile`, `docker-compose.yml`)

Bir görüntüyü komut satırından işlemek için (`pip install -e .[ml]` gerekir):

```bash
python -m yolhasar.cli yol.jpg --kaydet       # ciktilar/sonuc.png + rapor.json, SQLite'a kayıt
python -m yolhasar.cli yol.jpg --guven 0.4 --tta-yok
python -m yolhasar.cli yol.mp4 --aralik 1 --enlem 39.92 --boylam 32.85 --kaydet   # video
```

Ön işleme adımlarını bir görüntü üzerinde görmek için:

```bash
python scripts/on_isleme_demo.py yol.jpg adimlar.png
```

API'yi ve web panelini başlatmak için:

```bash
python -m yolhasar.api                 # panel: http://127.0.0.1:8000  belgeler: /docs
uvicorn web.api:app --port 8000        # aynı uygulama
```

Ayrıntılar: [web/README.md](web/README.md), backend sözleşmesi:
[web/API_SOZLESMESI.md](web/API_SOZLESMESI.md).
