"""YOLO ve klasik görüntü işleme yöntemlerini birleştiren tespit hattı."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from yolhasar.classical.pipeline import klasik_tespit
from yolhasar.gps import gps_oku
from yolhasar.models import Rapor
from yolhasar.preprocessing import kaydet, yukle


def yolo_tespit(
    goruntu: np.ndarray,
    goruntu_adi: str = "",
    model_yolu: str | Path | None = None,
    guven_esigi: float = 0.25,
) -> tuple[Rapor, np.ndarray]:
    """YOLO ile görüntüdeki hasarları tespit eder ve işaretlenmiş görüntüyü döndürür."""

    from yolhasar.ml.cikarim import YoloTespitci
    from yolhasar.ml.cizim import isaretle

    try:
        tespitci = YoloTespitci(
            model_dosyasi=model_yolu,
            guven_esigi=guven_esigi,
        )
    except ModuleNotFoundError as hata:
        if hata.name == "ultralytics":
            raise RuntimeError(
                "YOLO için ultralytics kurulmalı: "
                "pip install .[ml] (veya --yontem klasik kullanın)."
            ) from hata
        raise

    rapor = tespitci.tespit(goruntu, goruntu_adi)
    rapor.yontem = "yolo"
    rapor.model = tespitci.model_adi

    isaretlenmis = isaretle(goruntu, rapor)

    return rapor, isaretlenmis

def dosyadan_tespit(
    girdi: str | Path,
    yontem: str = "yolo",
    goruntu_cikti: str | Path | None = None,
    rapor_cikti: str | Path | None = None,
    model_yolu: str | Path | None = None,
    guven_esigi: float = 0.25,
    min_alan: float = 20.0,
) -> Rapor:
    """Görüntüyü seçilen yöntemle işler ve sonuçları isteğe bağlı kaydeder."""

    girdi = Path(girdi)

    if yontem not in ("yolo", "klasik"):
        raise ValueError("Yöntem 'yolo' veya 'klasik' olmalıdır.")

    goruntu = yukle(girdi)

    if yontem == "yolo":
        rapor, isaretlenmis = yolo_tespit(
            goruntu=goruntu,
            goruntu_adi=str(girdi),
            model_yolu=model_yolu,
            guven_esigi=guven_esigi,
        )
    else:
        rapor, isaretlenmis = klasik_tespit(
            goruntu=goruntu,
            min_alan=min_alan,
        )

    rapor.goruntu = str(girdi)
    rapor.konum = gps_oku(girdi)
    rapor.puana_gore_sirala()

    if goruntu_cikti is not None:
        goruntu_cikti = Path(goruntu_cikti)
        goruntu_cikti.parent.mkdir(parents=True, exist_ok=True)
        kaydet(isaretlenmis, goruntu_cikti)

    if rapor_cikti is not None:
        rapor_cikti = Path(rapor_cikti)
        rapor_cikti.parent.mkdir(parents=True, exist_ok=True)
        rapor_cikti.write_text(
            rapor.json(),
            encoding="utf-8",
        )

    return rapor
