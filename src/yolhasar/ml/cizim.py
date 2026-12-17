"""Tespit kutularını Türkçe etiketlerle görüntüye çizme."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from yolhasar.models import HasarTuru, Rapor

# RGB; web panelindeki renklerle aynı (web/static/js/ortak.js → TURLER).
TUR_RENKLERI = {
    HasarTuru.BOYUNA_CATLAK: (49, 102, 224),
    HasarTuru.ENINE_CATLAK: (14, 159, 174),
    HasarTuru.TIMSAH_SIRTI: (137, 87, 229),
    HasarTuru.CUKUR: (214, 51, 108),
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
