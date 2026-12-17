"""Klasik hasar tespit pipeline testleri."""

import cv2
import numpy as np
import pytest

from yolhasar.classical.pipeline import dosyadan_tespit, klasik_tespit
from yolhasar.models import Rapor


def test_bos_goruntu_hata_verir():
    goruntu = np.array([])

    with pytest.raises(ValueError):
        klasik_tespit(goruntu)


def test_renkli_olmayan_goruntu_hata_verir():
    goruntu = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        klasik_tespit(goruntu)


def test_gecersiz_min_alan_hata_verir():
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    with pytest.raises(ValueError):
        klasik_tespit(goruntu, min_alan=-1)


def test_pipeline_rapor_ve_goruntu_dondurur():
    goruntu = np.zeros((200, 300, 3), dtype=np.uint8)

    rapor, isaretlenmis = klasik_tespit(goruntu)

    assert isinstance(rapor, Rapor)
    assert isaretlenmis.shape == goruntu.shape
    assert rapor.genislik == 300
    assert rapor.yukseklik == 200


def test_dosyadan_tespit_cikti_olusturur(tmp_path):
    goruntu = np.zeros((200, 300, 3), dtype=np.uint8)

    girdi = tmp_path / "test.jpg"
    goruntu_cikti = tmp_path / "sonuc.png"
    rapor_cikti = tmp_path / "rapor.json"

    assert cv2.imwrite(str(girdi), goruntu)

    rapor = dosyadan_tespit(
        girdi_yolu=girdi,
        goruntu_cikti_yolu=goruntu_cikti,
        rapor_cikti_yolu=rapor_cikti,
    )

    assert isinstance(rapor, Rapor)
    assert goruntu_cikti.exists()
    assert rapor_cikti.exists()
    assert rapor.goruntu == str(girdi)

def test_klasik_pipeline_yontem_bilgisi():
    goruntu = np.zeros((200, 300, 3), dtype=np.uint8)

    rapor, _ = klasik_tespit(goruntu)

    assert rapor.yontem == "klasik"
    assert rapor.model is None


def test_klasik_pipeline_tespit_listesi_olusturur():
    goruntu = np.zeros((200, 300, 3), dtype=np.uint8)

    rapor, _ = klasik_tespit(goruntu)

    assert isinstance(rapor.tespitler, list)
