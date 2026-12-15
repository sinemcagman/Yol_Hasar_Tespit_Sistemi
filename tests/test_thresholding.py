import numpy as np
import pytest

from yolhasar.classical.thresholding import uyarlamali_esikleme


def test_esikleme_cikti_boyutu_ve_tipi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    goruntu[30:70, 30:70] = 255

    sonuc = uyarlamali_esikleme(goruntu)

    assert sonuc.shape == goruntu.shape
    assert sonuc.dtype == np.uint8
    assert set(np.unique(sonuc)).issubset({0, 255})


def test_esikleme_renkli_goruntu_reddeder():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        uyarlamali_esikleme(goruntu)


def test_esikleme_cift_blok_boyutunu_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        uyarlamali_esikleme(goruntu, blok_boyutu=10)


def test_esikleme_kucuk_blok_boyutunu_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        uyarlamali_esikleme(goruntu, blok_boyutu=1)