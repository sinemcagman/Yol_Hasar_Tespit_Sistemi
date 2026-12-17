"""Kenar çıkarımı: Canny ve Sobel algoritmaları."""

from __future__ import annotations

import cv2
import numpy as np


def canny_kenar(
    goruntu: np.ndarray,
    alt_esik: int = 50,
    ust_esik: int = 150,
) -> np.ndarray:
    """Canny algoritmasıyla görüntüdeki kenarları bulur."""

    if goruntu.ndim != 2:
        raise ValueError("Canny gri tonlamalı görüntü bekler.")

    if not (0 <= alt_esik < ust_esik <= 255):
        raise ValueError("Eşik değerleri 0-255 arasında olmalı.")

    return cv2.Canny(goruntu, alt_esik, ust_esik)


def sobel_kenar(goruntu: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Sobel algoritmasıyla yatay, dikey ve toplam gradyanı hesaplar."""

    if goruntu.ndim != 2:
        raise ValueError("Sobel gri tonlamalı görüntü bekler.")

    yatay = cv2.Sobel(goruntu, cv2.CV_64F, 1, 0, ksize=3)
    dikey = cv2.Sobel(goruntu, cv2.CV_64F, 0, 1, ksize=3)

    toplam = cv2.magnitude(yatay, dikey)
    toplam = np.uint8(np.clip(toplam, 0, 255))

    return yatay, dikey, toplam
