import cv2
import numpy as np
import pytest

from yolhasar.classical.contours import (
    kontur_ozellikleri,
    konturlari_bul,
)


def test_kontur_bulma():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (20, 20), (60, 60), 255, -1)

    konturlar = konturlari_bul(goruntu)

    assert len(konturlar) == 1


def test_kucuk_konturlar_filtrelenir():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (20, 20), (25, 25), 255, -1)

    konturlar = konturlari_bul(goruntu, min_alan=100)

    assert len(konturlar) == 0


def test_birden_fazla_kontur_bulma():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    cv2.rectangle(goruntu, (10, 10), (30, 30), 255, -1)
    cv2.rectangle(goruntu, (60, 60), (90, 90), 255, -1)

    konturlar = konturlari_bul(goruntu)

    assert len(konturlar) == 2


def test_kontur_ozellikleri():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (20, 30), (60, 70), 255, -1)

    konturlar = konturlari_bul(goruntu)
    ozellikler = kontur_ozellikleri(konturlar[0])

    assert ozellikler["alan"] == 1600.0
    assert ozellikler["x"] == 20
    assert ozellikler["y"] == 30
    assert ozellikler["genislik"] == 41
    assert ozellikler["yukseklik"] == 41


def test_kontur_ozellikleri_bos_konturu_reddeder():
    bos_kontur = np.array([], dtype=np.int32)

    with pytest.raises(ValueError):
        kontur_ozellikleri(bos_kontur)


def test_renkli_goruntu_reddedilir():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        konturlari_bul(goruntu)


def test_negatif_minimum_alan_reddedilir():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        konturlari_bul(goruntu, min_alan=-1)
