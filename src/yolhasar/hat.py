"""YOLOv8 ile uçtan uca tespit hattı: görüntü → rapor (+ işaretli görüntü, JSON).

CLI ve web sunucusu aynı hattı kullanır. Model yüklemek pahalı olduğu için
uzun yaşayan süreçler (API) bir ``YoloTespitci`` oluşturup ``tespitci=`` ile verir.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from yolhasar.gps import gps_oku
from yolhasar.models import Rapor
from yolhasar.preprocessing import kaydet, yukle

VARSAYILAN_GUVEN = 0.30


def tespitci_olustur(
    model_yolu: str | Path | None = None,
    guven_esigi: float = VARSAYILAN_GUVEN,
    tta: bool = True,
):
    """``YoloTespitci`` oluşturur; ultralytics yoksa anlaşılır bir hata verir."""

    try:
        from yolhasar.ml.cikarim import YoloTespitci

        return YoloTespitci(model_dosyasi=model_yolu, guven_esigi=guven_esigi, tta=tta)
    except ModuleNotFoundError as hata:
        if hata.name == "ultralytics":
            raise RuntimeError("YOLO için ultralytics kurulmalı: pip install -e .[ml]") from hata
        raise


def yolo_tespit(
    goruntu: np.ndarray,
    goruntu_adi: str = "",
    tespitci=None,
    model_yolu: str | Path | None = None,
    guven_esigi: float = VARSAYILAN_GUVEN,
    tta: bool = True,
) -> tuple[Rapor, np.ndarray]:
    """Görüntüdeki hasarları tespit eder; rapor ve işaretlenmiş görüntüyü döndürür."""

    from yolhasar.ml.cizim import isaretle

    tespitci = tespitci or tespitci_olustur(model_yolu, guven_esigi, tta)
    rapor = tespitci.tespit(goruntu, goruntu_adi)
    rapor.yontem = "yolo"
    rapor.model = getattr(tespitci, "model_adi", rapor.model)
    return rapor, isaretle(goruntu, rapor)


def dosyadan_tespit(
    girdi: str | Path,
    goruntu_cikti: str | Path | None = None,
    rapor_cikti: str | Path | None = None,
    tespitci=None,
    model_yolu: str | Path | None = None,
    guven_esigi: float = VARSAYILAN_GUVEN,
    tta: bool = True,
) -> Rapor:
    """Görüntü dosyasını işler, GPS konumunu ekler, çıktıları isteğe bağlı kaydeder."""

    girdi = Path(girdi)
    goruntu = yukle(girdi)
    rapor, isaretlenmis = yolo_tespit(
        goruntu,
        goruntu_adi=str(girdi),
        tespitci=tespitci,
        model_yolu=model_yolu,
        guven_esigi=guven_esigi,
        tta=tta,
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
        rapor_cikti.write_text(rapor.json(), encoding="utf-8")

    return rapor
