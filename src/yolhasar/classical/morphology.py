"""Morfolojik görüntü işleme işlemleri."""

from __future__ import annotations

import cv2
import numpy as np


def morfolojik_acma(
    goruntu: np.ndarray,
    cekirdek_boyutu: int = 3,
) -> np.ndarray:
    """Küçük gürültüleri temizlemek için morfolojik açma uygular."""

    if goruntu.ndim != 2:
        raise ValueError("Morfolojik işlem gri tonlamalı görüntü bekler.")

    if cekirdek_boyutu < 3 or cekirdek_boyutu % 2 == 0:
        raise ValueError("Çekirdek boyutu 3 veya daha büyük tek sayı olmalı.")

    cekirdek = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (cekirdek_boyutu, cekirdek_boyutu),
    )

    return cv2.morphologyEx(goruntu, cv2.MORPH_OPEN, cekirdek)


def morfolojik_kapama(
    goruntu: np.ndarray,
    cekirdek_boyutu: int = 3,
) -> np.ndarray:
    """Hasar bölgelerindeki küçük boşlukları kapatır."""

    if goruntu.ndim != 2:
        raise ValueError("Morfolojik işlem gri tonlamalı görüntü bekler.")

    if cekirdek_boyutu < 3 or cekirdek_boyutu % 2 == 0:
        raise ValueError("Çekirdek boyutu 3 veya daha büyük tek sayı olmalı.")

    cekirdek = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (cekirdek_boyutu, cekirdek_boyutu),
    )

    return cv2.morphologyEx(goruntu, cv2.MORPH_CLOSE, cekirdek)
