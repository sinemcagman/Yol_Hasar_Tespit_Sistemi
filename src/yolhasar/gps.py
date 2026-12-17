"""Fotoğraflardan EXIF GPS koordinatlarını okuma."""

from __future__ import annotations

from pathlib import Path

from PIL import ExifTags, Image

from yolhasar.models import Konum


def _dereceye_cevir(deger: tuple) -> float:
    """Derece-dakika-saniye koordinatını ondalık dereceye çevirir."""

    derece, dakika, saniye = (float(parca) for parca in deger)

    return derece + dakika / 60 + saniye / 3600


def gps_oku(goruntu_yolu: str | Path) -> Konum | None:
    """Fotoğrafın EXIF bilgilerinden GPS koordinatlarını okur.

    GPS bilgisi bulunmuyorsa None döndürür.
    """

    with Image.open(goruntu_yolu) as goruntu:
        exif = goruntu.getexif()

        if not exif:
            return None

        gps_verisi = exif.get_ifd(ExifTags.IFD.GPSInfo)

    if not gps_verisi:
        return None

    enlem = gps_verisi.get(2)
    enlem_yon = gps_verisi.get(1)
    boylam = gps_verisi.get(4)
    boylam_yon = gps_verisi.get(3)

    if not all((enlem, enlem_yon, boylam, boylam_yon)):
        return None

    enlem_deger = _dereceye_cevir(enlem)
    boylam_deger = _dereceye_cevir(boylam)

    if enlem_yon == "S":
        enlem_deger *= -1

    if boylam_yon == "W":
        boylam_deger *= -1

    return Konum(
        enlem=enlem_deger,
        boylam=boylam_deger,
    )
