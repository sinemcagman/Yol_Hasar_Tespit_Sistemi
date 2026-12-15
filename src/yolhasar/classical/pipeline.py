
"""Klasik görüntü işleme tabanlı yol hasarı tespit hattı."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from yolhasar.gps import gps_oku

from yolhasar.classical.edges import canny_kenar
from yolhasar.classical.thresholding import uyarlamali_esikleme
from yolhasar.classical.morphology import morfolojik_acma, morfolojik_kapama
from yolhasar.classical.contours import konturlari_bul
from yolhasar.classical.classification import hasar_siniflandir

from yolhasar.models import (
    Kutu,
    Rapor,
    Tespit,
    Siddet,
    siddet_puani,
)

from yolhasar.preprocessing import yukle, kaydet, on_isle
def klasik_tespit(
    goruntu: np.ndarray,
    min_alan: float = 20.0,
) -> tuple[Rapor, np.ndarray]:
    """Görüntüdeki olası yol hasarlarını tespit eder."""

    if goruntu is None or goruntu.size == 0:
        raise ValueError("İşlenecek görüntü boş olamaz.")

    if goruntu.ndim != 3 or goruntu.shape[2] != 3:
        raise ValueError("Görüntü BGR renk formatında olmalı.")

    if min_alan < 0:
        raise ValueError("Minimum alan negatif olamaz.")

    yukseklik, genislik = goruntu.shape[:2]

    # Görüntünün ön işlenmesi
    sonuc = on_isle(goruntu)
    islenmis = sonuc.goruntu
    olcek = sonuc.olcek

    # Kenar ve hasar bölgelerinin belirlenmesi
    kenarlar = canny_kenar(islenmis)
    esiklenmis = uyarlamali_esikleme(islenmis)

    birlesik = cv2.bitwise_or(kenarlar, esiklenmis)
    temizlenmis = morfolojik_acma(birlesik)
    temizlenmis = morfolojik_kapama(temizlenmis)

    # Konturların bulunması
    konturlar = konturlari_bul(temizlenmis, min_alan)

    tespitler = []
    isaretlenmis = goruntu.copy()

    resim_alani = float(genislik * yukseklik)

    for kontur in konturlar:
        try:
            tur = hasar_siniflandir(kontur)
        except ValueError:
            continue

        x, y, w, h = cv2.boundingRect(kontur)

        # Koordinatları orijinal görüntü boyutuna dönüştür
        x = x / olcek
        y = y / olcek
        w = w / olcek
        h = h / olcek

        kutu = Kutu(
            x=float(x),
            y=float(y),
            genislik=float(w),
            yukseklik=float(h),
        )

        guven = 0.5

        puan = siddet_puani(
            tur=tur,
            kutu=kutu,
            guven=guven,
            resim_alani=resim_alani,
        )

        siddet = Siddet.puandan(puan)

        tespitler.append(
            Tespit(
                tur=tur,
                kutu=kutu,
                guven=guven,
                puan=puan,
                siddet=siddet,
            )
        )

        cv2.rectangle(
            isaretlenmis,
            (int(x), int(y)),
            (int(x + w), int(y + h)),
            (0, 0, 255),
            2,
        )

        cv2.putText(
            isaretlenmis,
            f"{tur.value} - {siddet.value}",
            (int(x), max(20, int(y) - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 0, 255),
            2,
        )

    rapor = Rapor(
        goruntu="",
        genislik=genislik,
        yukseklik=yukseklik,
        tespitler=tespitler,
    )

    return rapor, isaretlenmis

def dosyadan_tespit(
    girdi_yolu: str | Path,
    goruntu_cikti_yolu: str | Path,
    rapor_cikti_yolu: str | Path,
    min_alan: float = 20.0,
) -> Rapor:
    """Görüntüyü dosyadan okur, hasarları tespit eder ve sonuçları kaydeder."""

    girdi_yolu = Path(girdi_yolu)
    goruntu_cikti_yolu = Path(goruntu_cikti_yolu)
    rapor_cikti_yolu = Path(rapor_cikti_yolu)

    goruntu = yukle(girdi_yolu)

    rapor, isaretlenmis = klasik_tespit(
        goruntu=goruntu,
        min_alan=min_alan,
    )

    goruntu_cikti_yolu.parent.mkdir(parents=True, exist_ok=True)
    rapor_cikti_yolu.parent.mkdir(parents=True, exist_ok=True)

    kaydet(isaretlenmis, goruntu_cikti_yolu)

    rapor.goruntu = str(girdi_yolu)
    rapor.konum = gps_oku(girdi_yolu)

    rapor_cikti_yolu.write_text(
        rapor.json(),
        encoding="utf-8",
    )

    return rapor 