"""Geometrik özelliklere göre kural tabanlı hasar sınıflandırması."""

from __future__ import annotations

import cv2
import numpy as np

from yolhasar.classical.contours import kontur_ozellikleri
from yolhasar.models import HasarTuru


def hasar_siniflandir(kontur: np.ndarray) -> HasarTuru:
    """Konturun geometrik özelliklerine göre olası hasar türünü tahmin eder."""

    ozellikler = kontur_ozellikleri(kontur)

    alan = ozellikler["alan"]
    oran = ozellikler["en_boy_orani"]

    if alan < 20:
        raise ValueError("Hasar bölgesi sınıflandırma için çok küçük.")

    # Yatay uzanan ince yapılar.
    if oran >= 3:
        return HasarTuru.ENINE_CATLAK

    # Dikey uzanan ince yapılar.
    if oran <= 1 / 3:
        return HasarTuru.BOYUNA_CATLAK

    # Kareye yakın bölgelerde konturun karmaşıklığını incele.
    if alan >= 500 and 0.5 <= oran <= 2:
        cevre = cv2.arcLength(kontur, True)
        dairesellik = (4 * np.pi * alan) / (cevre ** 2) if cevre > 0 else 0

        if dairesellik < 0.65:
            return HasarTuru.TIMSAH_SIRTI

        return HasarTuru.CUKUR

    return HasarTuru.TIMSAH_SIRTI
