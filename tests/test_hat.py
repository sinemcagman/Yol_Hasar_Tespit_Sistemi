import numpy as np
import pytest

from yolhasar import hat
from yolhasar.models import Rapor


def test_yolo_tespit_ortak_rapor_dondurur(monkeypatch):
    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    beklenen_rapor = Rapor(
        goruntu="test.jpg",
        genislik=100,
        yukseklik=100,
    )

    class SahteYoloTespitci:
        def __init__(self, model_dosyasi=None, guven_esigi=0.25):
            self.model_adi = "fake.pt"

        def tespit(self, goruntu, goruntu_adi):
            return beklenen_rapor

    def sahte_isaretle(goruntu, rapor):
        return goruntu.copy()

    monkeypatch.setattr(
        "yolhasar.ml.cikarim.YoloTespitci",
        SahteYoloTespitci,
    )
    monkeypatch.setattr(
        "yolhasar.ml.cizim.isaretle",
        sahte_isaretle,
    )

    rapor, isaretlenmis = hat.yolo_tespit(goruntu)

    assert rapor.yontem == "yolo"
    assert rapor.model == "fake.pt"
    assert isinstance(rapor, Rapor)
    assert isaretlenmis.shape == goruntu.shape


def test_gecersiz_yontem_hata_verir():
    with pytest.raises(ValueError):
        hat.dosyadan_tespit("test.jpg", yontem="gecersiz")

def test_dosyadan_klasik_tespit(monkeypatch, tmp_path):
    goruntu_yolu = tmp_path / "test.jpg"
    goruntu_yolu.touch()

    beklenen_rapor = Rapor(
        goruntu=str(goruntu_yolu),
        genislik=100,
        yukseklik=100,
        yontem="klasik",
    )

    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    monkeypatch.setattr(hat, "yukle", lambda yol: goruntu)
    monkeypatch.setattr(
        hat,
        "klasik_tespit",
        lambda goruntu, min_alan: (beklenen_rapor, goruntu),
    )
    monkeypatch.setattr(hat, "gps_oku", lambda yol: None)

    rapor = hat.dosyadan_tespit(
        goruntu_yolu,
        yontem="klasik",
    )

    assert rapor.yontem == "klasik"
    assert rapor.goruntu == str(goruntu_yolu)
    assert rapor.konum is None

def test_dosyadan_tespit_sonuclari_kaydeder(monkeypatch, tmp_path):
    goruntu_yolu = tmp_path / "test.jpg"
    goruntu_yolu.touch()

    goruntu_cikti = tmp_path / "sonuc" / "isaretli.jpg"
    rapor_cikti = tmp_path / "sonuc" / "rapor.json"

    goruntu = np.zeros((100, 100, 3), dtype=np.uint8)

    beklenen_rapor = Rapor(
        goruntu=str(goruntu_yolu),
        genislik=100,
        yukseklik=100,
        yontem="klasik",
    )

    kaydedilen_goruntu = {}

    monkeypatch.setattr(hat, "yukle", lambda yol: goruntu)
    monkeypatch.setattr(
        hat,
        "klasik_tespit",
        lambda goruntu, min_alan: (beklenen_rapor, goruntu),
    )
    monkeypatch.setattr(hat, "gps_oku", lambda yol: None)

    def sahte_kaydet(goruntu, yol):
        kaydedilen_goruntu["yol"] = yol
        kaydedilen_goruntu["goruntu"] = goruntu

    monkeypatch.setattr(hat, "kaydet", sahte_kaydet)

    rapor = hat.dosyadan_tespit(
        goruntu_yolu,
        yontem="klasik",
        goruntu_cikti=goruntu_cikti,
        rapor_cikti=rapor_cikti,
    )

    assert rapor_cikti.exists()
    assert rapor_cikti.read_text(encoding="utf-8")
    assert kaydedilen_goruntu["yol"] == goruntu_cikti
    assert kaydedilen_goruntu["goruntu"].shape == goruntu.shape