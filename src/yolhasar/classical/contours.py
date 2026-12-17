"""Hasar bölgelerinin kontur analizi ve geometrik özellikleri."""

from __future__ import annotations

import cv2
import numpy as np


def konturlari_bul(
    goruntu: np.ndarray,
    min_alan: float = 10.0,
) -> list[np.ndarray]:
    """İkili görüntüdeki hasar bölgelerinin konturlarını bulur."""

    if goruntu.ndim != 2:
        raise ValueError("Kontur analizi gri tonlamalı görüntü bekler.")

    if min_alan < 0:
        raise ValueError("Minimum alan negatif olamaz.")

    konturlar, _ = cv2.findContours(
        goruntu,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )

    return [
        kontur
        for kontur in konturlar
        if cv2.contourArea(kontur) >= min_alan
    ]


def kontur_ozellikleri(kontur: np.ndarray) -> dict[str, float | int]:
    """Bir konturun alan, çevre ve boyut bilgilerini hesaplar."""

    if kontur.size == 0:
        raise ValueError("Boş kontur analiz edilemez.")

    alan = cv2.contourArea(kontur)
    cevre = cv2.arcLength(kontur, True)

    x, y, genislik, yukseklik = cv2.boundingRect(kontur)

    en_boy_orani = (
        genislik / yukseklik if yukseklik > 0 else 0.0
    )

    return {
        "alan": float(alan),
        "cevre": float(cevre),
        "x": int(x),
        "y": int(y),
        "genislik": int(genislik),
        "yukseklik": int(yukseklik),
        "en_boy_orani": float(en_boy_orani),
    }
