"""Klasik görüntü işleme ile YOLOv8'i etiketli görüntülerde karşılaştırır (ROADMAP PR 13).

Doğruluk (IoU ≥ 0.5'te precision / recall / F1, sınıf bazında) ve hız (ms/görüntü)
ölçülür; sonuçlar ``degerlendirme/karsilastirma/`` altına JSON, Markdown ve örnek
görseller olarak yazılır.

Kullanım:
    python karsilastir.py                           # veri/yolo doğrulama seti (2.825 görüntü)
    python karsilastir.py --veri klasor/ --sinir 50 # jpg + Pascal VOC xml içeren klasör
    python karsilastir.py --ornek 8                 # 8 örnek karşılaştırma görseli kaydet
"""
import argparse
import json
import logging
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ayarlar import PROJE_KLASORU, YOLO_KLASORU  # noqa: E402

from yolhasar.classical.pipeline import klasik_tespit  # noqa: E402
from yolhasar.ml import YoloTespitci  # noqa: E402
from yolhasar.ml.cizim import isaretle  # noqa: E402
from yolhasar.ml.karsilastirma import (  # noqa: E402
    YontemSonucu,
    markdown_tablo,
    ornekleri_bul,
    rapordan,
    sonuca_ekle,
)
from yolhasar.models import Rapor  # noqa: E402
from yolhasar.preprocessing import kaydet, yukle  # noqa: E402

log = logging.getLogger("karsilastir")
CIKTI = PROJE_KLASORU / "degerlendirme" / "karsilastirma"


def _panel(img: np.ndarray, baslik: str, yukseklik: int = 360) -> np.ndarray:
    olcek = yukseklik / img.shape[0]
    p = cv2.resize(img, (round(img.shape[1] * olcek), yukseklik), interpolation=cv2.INTER_AREA)
    cv2.rectangle(p, (0, 0), (p.shape[1], 30), (32, 35, 39), -1)
    cv2.putText(p, baslik, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                cv2.LINE_AA)
    return p


def ornek_gorsel(img, gercekler, klasik: Rapor, yolo: Rapor) -> np.ndarray:
    gercek = Rapor("", img.shape[1], img.shape[0])
    for g in gercekler:
        gercek.ekle(g.tur, g.kutu, 1.0)
    return np.hstack([
        _panel(isaretle(img, gercek), f"Gercek ({len(gercekler)})"),
        _panel(isaretle(img, klasik), f"Klasik ({len(klasik.tespitler)})"),
        _panel(isaretle(img, yolo), f"YOLOv8 ({len(yolo.tespitler)})"),
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--veri", type=Path, default=YOLO_KLASORU,
                    help="veri/yolo düzeni ya da jpg+xml klasörü")
    ap.add_argument("--model", type=Path, default=None)
    ap.add_argument("--guven", type=float, default=0.30)
    ap.add_argument("--imgsz", default="oto", help="'oto' (uyarlamalı) ya da sabit boyut, ör. 640")
    ap.add_argument("--tta-yok", action="store_true", help="test anı artırmayı kapat")
    ap.add_argument("--iou", type=float, default=0.5)
    ap.add_argument("--sinir", type=int, default=0, help="en fazla bu kadar görüntü (0 = hepsi)")
    ap.add_argument("--ornek", type=int, default=6, help="kaydedilecek örnek görsel sayısı")
    ap.add_argument("--cikti", type=Path, default=CIKTI)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    ornekler = ornekleri_bul(a.veri)
    if a.sinir:
        ornekler = ornekler[: a.sinir]
    if not ornekler:
        raise SystemExit(f"{a.veri} içinde etiketli görüntü bulunamadı.")
    log.info("%d görüntü karşılaştırılacak", len(ornekler))

    imgsz = a.imgsz if a.imgsz == "oto" else int(a.imgsz)
    yolo = YoloTespitci(a.model, guven_esigi=a.guven, imgsz=imgsz, tta=not a.tta_yok)
    klasik_s, yolo_s = YontemSonucu("Klasik"), YontemSonucu("YOLOv8")
    (a.cikti / "ornekler").mkdir(parents=True, exist_ok=True)
    yolo.tespit(yukle(ornekler[0][0]))  # ısınma: ilk çağrı CUDA başlatır, süreye katılmaz

    for i, (yol, etiket_oku) in enumerate(ornekler, 1):
        img = yukle(yol)
        gercekler = etiket_oku(img.shape[1], img.shape[0])

        bas = time.perf_counter()
        klasik_rapor, _ = klasik_tespit(img)
        klasik_ms = (time.perf_counter() - bas) * 1000
        bas = time.perf_counter()
        yolo_rapor = yolo.tespit(img)
        yolo_ms = (time.perf_counter() - bas) * 1000

        sonuca_ekle(klasik_s, rapordan(klasik_rapor), gercekler, klasik_ms, a.iou)
        sonuca_ekle(yolo_s, rapordan(yolo_rapor), gercekler, yolo_ms, a.iou)
        if i <= a.ornek:
            kaydet(ornek_gorsel(img, gercekler, klasik_rapor, yolo_rapor),
                   a.cikti / "ornekler" / f"{yol.stem}.jpg")
        if i % 200 == 0:
            log.info("%d / %d", i, len(ornekler))

    sonuc = {
        "veri": a.veri.as_posix(), "iou_esigi": a.iou, "yolo_guven_esigi": a.guven,
        "yolo_imgsz": a.imgsz, "yolo_tta": not a.tta_yok,
        "model": yolo.model_adi,
        "yontemler": [klasik_s.sozluk(), yolo_s.sozluk()],
    }
    (a.cikti / "sonuc.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    tablo = markdown_tablo([klasik_s, yolo_s])
    (a.cikti / "sonuc.md").write_text(
        f"# Klasik yöntem ile YOLOv8 karşılaştırması\n\n"
        f"Veri: `{a.veri.as_posix()}` · {len(ornekler)} görüntü · IoU ≥ {a.iou} · "
        f"YOLO güven eşiği {a.guven}, boyut {a.imgsz}, TTA {'kapalı' if a.tta_yok else 'açık'}"
        f"\n\n{tablo}\n", encoding="utf-8")
    print("\n" + tablo)
    log.info("Sonuçlar -> %s", a.cikti)


if __name__ == "__main__":
    main()
