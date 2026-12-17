import numpy as np
import pytest

from yolhasar.classical.edges import canny_kenar, sobel_kenar


def test_canny_cikti_boyutu_ve_tipi():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    goruntu[30:70, 30:70] = 255

    sonuc = canny_kenar(goruntu)

    assert sonuc.shape == goruntu.shape
    assert sonuc.dtype == np.uint8


def test_canny_renkli_goruntu_reddeder():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        canny_kenar(goruntu)


def test_canny_gecersiz_esik_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        canny_kenar(goruntu, 150, 50)


def test_sobel_cikti_boyutlari():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    goruntu[30:70, 30:70] = 255

    yatay, dikey, toplam = sobel_kenar(goruntu)

    assert yatay.shape == goruntu.shape
    assert dikey.shape == goruntu.shape
    assert toplam.shape == goruntu.shape
    assert toplam.dtype == np.uint8


def test_sobel_renkli_goruntu_reddeder():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        sobel_kenar(goruntu)
