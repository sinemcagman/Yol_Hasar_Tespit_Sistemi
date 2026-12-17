import cv2
import numpy as np
import pytest

from yolhasar.classical.classification import hasar_siniflandir
from yolhasar.models import HasarTuru


def test_yatay_catlak_siniflandirmasi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (10, 45), (90, 50), 255, -1)

    kontur = cv2.findContours(
        goruntu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0][0]

    sonuc = hasar_siniflandir(kontur)

    assert sonuc == HasarTuru.ENINE_CATLAK


def test_dikey_catlak_siniflandirmasi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (45, 10), (50, 90), 255, -1)

    kontur = cv2.findContours(
        goruntu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0][0]

    sonuc = hasar_siniflandir(kontur)

    assert sonuc == HasarTuru.BOYUNA_CATLAK


def test_cukur_siniflandirmasi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (20, 20), (70, 70), 255, -1)

    kontur = cv2.findContours(
        goruntu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0][0]

    sonuc = hasar_siniflandir(kontur)

    assert sonuc == HasarTuru.CUKUR

def test_timsah_sirti_siniflandirmasi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    noktalar = np.array([
        [50, 15],
        [58, 35],
        [80, 20],
        [65, 43],
        [85, 55],
        [62, 60],
        [75, 85],
        [50, 68],
        [25, 85],
        [38, 60],
        [15, 55],
        [35, 43],
        [20, 20],
        [42, 35],
    ], dtype=np.int32)

    cv2.fillPoly(goruntu, [noktalar], 255)

    kontur = cv2.findContours(
        goruntu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0][0]

    sonuc = hasar_siniflandir(kontur)

    assert sonuc == HasarTuru.TIMSAH_SIRTI


def test_cok_kucuk_hasari_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    cv2.rectangle(goruntu, (10, 10), (12, 12), 255, -1)

    kontur = cv2.findContours(
        goruntu, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )[0][0]

    with pytest.raises(ValueError):
        hasar_siniflandir(kontur)
