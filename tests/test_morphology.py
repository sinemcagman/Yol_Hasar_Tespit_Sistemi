import numpy as np
import pytest

from yolhasar.classical.morphology import (
    morfolojik_acma,
    morfolojik_kapama,
)


def test_morfolojik_acma_cikti_boyutu():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    goruntu[30:70, 30:70] = 255

    sonuc = morfolojik_acma(goruntu)

    assert sonuc.shape == goruntu.shape
    assert sonuc.dtype == np.uint8


def test_morfolojik_kapama_cikti_boyutu():
    goruntu = np.zeros((100, 100), dtype=np.uint8)
    goruntu[30:70, 30:70] = 255

    sonuc = morfolojik_kapama(goruntu)

    assert sonuc.shape == goruntu.shape
    assert sonuc.dtype == np.uint8


def test_acma_renkli_goruntu_reddeder():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        morfolojik_acma(goruntu)


def test_kapama_renkli_goruntu_reddeder():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        morfolojik_kapama(goruntu)


def test_acma_gecersiz_cekirdek_boyutunu_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        morfolojik_acma(goruntu, cekirdek_boyutu=4)


def test_kapama_gecersiz_cekirdek_boyutunu_reddeder():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        morfolojik_kapama(goruntu, cekirdek_boyutu=2)
