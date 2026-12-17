"""Tespit kutularını Türkçe etiketlerle görüntüye çizme ve dosyadan YOLO tespiti."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from yolhasar.gps import gps_oku
from yolhasar.models import HasarTuru, Rapor
from yolhasar.preprocessing import kaydet, yukle

# RGB; web panelindeki renklerle aynı.
TUR_RENKLERI = {
    HasarTuru.BOYUNA_CATLAK: (30, 136, 216),
    HasarTuru.ENINE_CATLAK: (211, 156, 0),
    HasarTuru.TIMSAH_SIRTI: (178, 58, 166),
    HasarTuru.CUKUR: (221, 47, 47),
}
SIDDET_ADLARI = {"dusuk": "düşük", "orta": "orta", "yuksek": "yüksek", "kritik": "kritik"}
_FONT_ADAYLARI = [
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _font(boyut: int) -> ImageFont.ImageFont:
    for aday in _FONT_ADAYLARI:
        if Path(aday).exists():
            return ImageFont.truetype(aday, boyut)
    return ImageFont.load_default()


def isaretle(goruntu: np.ndarray, rapor: Rapor) -> np.ndarray:
    """Rapordaki tespitleri BGR görüntünün bir kopyasına çizer.

    ``cv2.putText`` Türkçe harfleri (ç, ş, ı, ğ) basamadığı için yazılar Pillow ile çizilir.
    """
    pil = Image.fromarray(cv2.cvtColor(goruntu, cv2.COLOR_BGR2RGB))
    ciz = ImageDraw.Draw(pil)
    kisa = min(goruntu.shape[:2])
    kalinlik = max(2, round(kisa / 300))
    font = _font(max(13, round(kisa / 40)))
    for t in rapor.tespitler:
        renk = TUR_RENKLERI[t.tur]
        k = t.kutu
        ciz.rectangle([k.x, k.y, k.x2, k.y2], outline=renk, width=kalinlik)
        yazi = f"{t.tur.ad} {t.guven:.2f} · {SIDDET_ADLARI[t.siddet.value]}"
        sol, ust, sag, alt = ciz.textbbox((0, 0), yazi, font=font)
        yuk = alt - ust + 6
        y = k.y - yuk if k.y - yuk >= 0 else k.y
        ciz.rectangle([k.x, y, k.x + sag - sol + 8, y + yuk], fill=renk)
        ciz.text((k.x + 4, y + 3 - ust), yazi, font=font, fill=(255, 255, 255))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def dosyadan_yolo_tespit(
    girdi_yolu: str | Path,
    goruntu_cikti_yolu: str | Path,
    rapor_cikti_yolu: str | Path,
    tespitci=None,
) -> Rapor:
    """Görüntüyü okur, YOLO ile tespit eder; işaretli görüntüyü ve JSON raporu kaydeder.

    ``yolhasar.classical.pipeline.dosyadan_tespit`` ile aynı arayüz ve çıktılar.
    """
    from yolhasar.ml.cikarim import YoloTespitci

    girdi_yolu = Path(girdi_yolu)
    tespitci = tespitci or YoloTespitci()
    goruntu = yukle(girdi_yolu)
    rapor = tespitci.tespit(goruntu, str(girdi_yolu))
    rapor.konum = gps_oku(girdi_yolu)

    goruntu_cikti_yolu = Path(goruntu_cikti_yolu)
    rapor_cikti_yolu = Path(rapor_cikti_yolu)
    goruntu_cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    rapor_cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    kaydet(isaretle(goruntu, rapor), goruntu_cikti_yolu)
    rapor_cikti_yolu.write_text(rapor.json(), encoding="utf-8")
    return rapor
