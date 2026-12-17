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
def test_esikleme_koyu_catlagi_beyaz_zemini_siyah_yapar():
    goruntu = np.full((100, 100), 180, dtype=np.uint8)

    # Gri asfalt üzerine koyu bir çatlak çiziyoruz.
    goruntu[48:52, 20:80] = 40

    sonuc = uyarlamali_esikleme(goruntu)

    # Çatlağın ortası beyaz olmalı.
    assert np.all(sonuc[49:51, 30:70] == 255)

    # Çatlaktan uzak zemin siyah olmalı.
    assert np.all(sonuc[10:30, 10:30] == 0)
