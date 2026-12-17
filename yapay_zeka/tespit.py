"""Eğitilmiş modelle yol hasarı tespiti. Web ekibi bu dosyadaki sınıfı içe aktarır:

    from tespit import HasarTespitci
    tespitci = HasarTespitci("modeller/yolov8s_rdd_best.pt")
    sonuc = tespitci.tespit_et("yol.jpg")      # dict -> JSON'a çevrilebilir
    tespitci.ciz("yol.jpg", sonuc)             # kutular çizilmiş görüntü (numpy, BGR)

Komut satırı:
    python tespit.py --kaynak ornek.jpg
    python tespit.py --kaynak klasor/ --cikti sonuclar/
    python tespit.py --kaynak video.mp4 --her-n 15
"""
import argparse
import json
import logging
from pathlib import Path

import goruntu_isleme as gi
import numpy as np
from ayarlar import PROJE_KLASORU, SINIF_ADLARI, SINIFLAR

GORUNTU_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_UZANTILARI = {".mp4", ".avi", ".mov", ".mkv"}
log = logging.getLogger("tespit")


def varsayilan_model() -> Path:
    """modeller/ klasöründeki en yeni .pt dosyası."""
    adaylar = sorted((PROJE_KLASORU / "modeller").glob("*.pt"), key=lambda p: p.stat().st_mtime)
    if not adaylar:
        raise FileNotFoundError("modeller/ içinde .pt yok. Önce: python egit.py")
    return adaylar[-1]


class HasarTespitci:
    def __init__(self, model_yolu: str | Path | None = None, guven_esigi: float = 0.25,
                 on_isleme: str = "otomatik", imgsz: int = 640):
        from ultralytics import YOLO
        self._model_yolu = Path(model_yolu) if model_yolu else varsayilan_model()
        self._model = YOLO(str(self._model_yolu))
        self.guven_esigi = guven_esigi
        self.on_isleme = on_isleme
        self.imgsz = imgsz

    @property
    def guven_esigi(self) -> float:
        return self._guven_esigi

    @guven_esigi.setter
    def guven_esigi(self, deger: float) -> None:
        if not 0.0 < deger < 1.0:
            raise ValueError("Güven eşiği 0 ile 1 arasında olmalı")
        self._guven_esigi = deger

    @property
    def model_adi(self) -> str:
        return self._model_yolu.name

    def _goruntu(self, kaynak: str | Path | np.ndarray) -> np.ndarray:
        return kaynak if isinstance(kaynak, np.ndarray) else gi.goruntu_oku(kaynak)

    def tespit_et(self, kaynak: str | Path | np.ndarray) -> dict:
        img = self._goruntu(kaynak)
        girdi = gi.on_isle(img, self.on_isleme)
        sonuc = self._model.predict(girdi, conf=self.guven_esigi, imgsz=self.imgsz,
                                    verbose=False)[0]
        tespitler = [
            {
                "sinif": SINIFLAR[int(k)],
                "ad": SINIF_ADLARI[SINIFLAR[int(k)]],
                "guven": round(float(c), 3),
                "kutu": [round(float(v), 1) for v in xyxy],
            }
            for xyxy, c, k in zip(sonuc.boxes.xyxy.tolist(), sonuc.boxes.conf.tolist(),
                                  sonuc.boxes.cls.tolist(), strict=True)
        ]
        yuk, gen = img.shape[:2]
        return {
            "kaynak": str(kaynak) if not isinstance(kaynak, np.ndarray) else None,
            "genislik": gen,
            "yukseklik": yuk,
            "model": self.model_adi,
            "tespitler": tespitler,
            "hasar": gi.hasar_puani(tespitler, gen, yuk),
        }

    def ciz(self, kaynak: str | Path | np.ndarray, sonuc: dict) -> np.ndarray:
        return gi.kutulari_ciz(self._goruntu(kaynak), sonuc["tespitler"])

    def video_tespit(self, yol: str | Path, her_n: int = 10) -> list[dict]:
        kareler = []
        for kare_no, kare in gi.video_kareleri(yol, her_n):
            sonuc = self.tespit_et(kare)
            sonuc["kare"] = kare_no
            kareler.append(sonuc)
        return kareler


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="Yol hasarı tespiti")
    ayristirici.add_argument("--kaynak", type=Path, required=True,
                             help="görüntü, klasör veya video")
    ayristirici.add_argument("--model", type=Path, default=None)
    ayristirici.add_argument("--guven", type=float, default=0.25)
    ayristirici.add_argument("--on-isleme", default="otomatik",
                             choices=["yok", "clahe", "tam", "otomatik"])
    ayristirici.add_argument("--cikti", type=Path, default=PROJE_KLASORU / "sonuclar")
    ayristirici.add_argument("--her-n", type=int, default=10, help="videoda her n. kare")
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    tespitci = HasarTespitci(args.model, args.guven, args.on_isleme)
    args.cikti.mkdir(parents=True, exist_ok=True)
    kaynak: Path = args.kaynak

    if kaynak.suffix.lower() in VIDEO_UZANTILARI:
        sonuclar = tespitci.video_tespit(kaynak, args.her_n)
        hedef = args.cikti / f"{kaynak.stem}.json"
        hedef.write_text(json.dumps(sonuclar, ensure_ascii=False, indent=2), encoding="utf-8")
        en_kotu = max(sonuclar, key=lambda s: s["hasar"]["puan"], default=None)
        log.info("%d kare incelendi -> %s", len(sonuclar), hedef)
        if en_kotu:
            log.info("En hasarlı kare: %d (puan %.1f)", en_kotu["kare"], en_kotu["hasar"]["puan"])
        return

    dosyalar = ([kaynak] if kaynak.is_file() else
                sorted(p for p in kaynak.iterdir() if p.suffix.lower() in GORUNTU_UZANTILARI))
    ozet = []
    for dosya in dosyalar:
        sonuc = tespitci.tespit_et(dosya)
        gi.goruntu_yaz(args.cikti / dosya.name, tespitci.ciz(dosya, sonuc))
        ozet.append(sonuc)
        h = sonuc["hasar"]
        print(f"{dosya.name:30s} {len(sonuc['tespitler']):2d} tespit  "
              f"puan={h['puan']:5.1f}  {h['seviye']}")
    (args.cikti / "sonuclar.json").write_text(
        json.dumps(ozet, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Çizilmiş görüntüler ve sonuclar.json -> %s", args.cikti)


if __name__ == "__main__":
    main()
