"""Uyarlamalı eşikleme ile yol hasarlarının belirginleştirilmesi."""

from __future__ import annotations

import cv2
import numpy as np


def uyarlamali_esikleme(
    goruntu: np.ndarray,
    blok_boyutu: int = 11,
    sabit: int = 2,
) -> np.ndarray:
    """Görüntüye uyarlamalı eşikleme uygular
    Koyu yol hasaralarını beyaz, açık zemin bölgelerini siyah belirginleştirir"""

    if goruntu.ndim != 2:
        raise ValueError("Eşikleme gri tonlamalı görüntü bekler.")

    if blok_boyutu < 3 or blok_boyutu % 2 == 0:
        raise ValueError("Blok boyutu 3 veya daha büyük tek sayı olmalı.")

    return cv2.adaptiveThreshold(
        goruntu,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        blok_boyutu,
        sabit,
    )
