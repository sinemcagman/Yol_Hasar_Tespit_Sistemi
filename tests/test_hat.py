"""Tespit hattı (yolhasar.hat) testleri. Sahte YOLO modeli kullanılır."""

import json

import numpy as np
import pytest
from test_ml import AYDINLIK, tespitci

from yolhasar import hat
from yolhasar.models import HasarTuru, Rapor
from yolhasar.preprocessing import kaydet


def test_yolo_tespit_yontem_ve_modeli_isaretler():
    t = tespitci([(10, 60, 200, 160, 0.9, 3)])

    rapor, isaretlenmis = hat.yolo_tespit(AYDINLIK, "yol.jpg", tespitci=t)

    assert isinstance(rapor, Rapor)
    assert (rapor.yontem, rapor.model) == ("yolo", t.model_adi)
    assert [d.tur for d in rapor.tespitler] == [HasarTuru.CUKUR]
    assert isaretlenmis.shape == AYDINLIK.shape
    assert not np.array_equal(isaretlenmis, AYDINLIK)


def test_tespitci_verilmezse_ayarlarla_olusturulur(monkeypatch):
    alinan = {}

    def sahte_olustur(model_yolu, guven_esigi, tta):
        alinan.update(model_yolu=model_yolu, guven_esigi=guven_esigi, tta=tta)
        return tespitci([])

    monkeypatch.setattr(hat, "tespitci_olustur", sahte_olustur)

    hat.yolo_tespit(AYDINLIK, model_yolu="best.pt", guven_esigi=0.5, tta=False)

    assert alinan == {"model_yolu": "best.pt", "guven_esigi": 0.5, "tta": False}


def test_ultralytics_yoksa_anlasilir_hata(monkeypatch):
    import yolhasar.ml.cikarim as cikarim

    class Eksik:
        def __init__(self, **_):
            raise ModuleNotFoundError("No module named 'ultralytics'", name="ultralytics")

    monkeypatch.setattr(cikarim, "YoloTespitci", Eksik)

    with pytest.raises(RuntimeError, match="ultralytics"):
        hat.tespitci_olustur()


def test_dosyadan_tespit_sonuclari_kaydeder(tmp_path):
    girdi = tmp_path / "yol görüntüsü.jpg"
    kaydet(AYDINLIK, girdi)
    goruntu_cikti = tmp_path / "sonuc" / "isaretli.png"
    rapor_cikti = tmp_path / "sonuc" / "rapor.json"

    rapor = hat.dosyadan_tespit(
        girdi,
        goruntu_cikti=goruntu_cikti,
        rapor_cikti=rapor_cikti,
        tespitci=tespitci([(10, 60, 200, 160, 0.9, 3)]),
    )

    assert goruntu_cikti.exists()
    kayitli = json.loads(rapor_cikti.read_text(encoding="utf-8"))
    assert kayitli["tespitler"][0]["tur"] == "D40"
    assert kayitli["yontem"] == "yolo"
    assert rapor.goruntu == str(girdi)
    assert rapor.konum is None


def test_dosyadan_tespit_cikti_istenmezse_dosya_yazmaz(tmp_path):
    girdi = tmp_path / "yol.jpg"
    kaydet(AYDINLIK, girdi)

    rapor = hat.dosyadan_tespit(girdi, tespitci=tespitci([]))

    assert rapor.tespitler == []
    assert sorted(p.name for p in tmp_path.iterdir()) == ["yol.jpg"]
