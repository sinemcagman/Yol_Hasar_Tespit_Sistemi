"""yolhasar.ml testleri. Sahte model kullanılır; ultralytics gerekmez."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from yolhasar.cli import argumanlari_olustur
from yolhasar.ml import (
    YoloTespitci,
    karanlikta_kontrast_ac,
    model_yolu,
    uyarlamali_imgsz,
    yolo_kullanilabilir,
)
from yolhasar.ml.cizim import dosyadan_yolo_tespit, isaretle
from yolhasar.models import HasarTuru, Rapor, Siddet
from yolhasar.preprocessing import kaydet


class SahteModel:
    """``ultralytics.YOLO`` gibi davranan sahte model."""

    def __init__(self, kutular, names=None):
        self.kutular = kutular  # [(x1, y1, x2, y2, guven, sinif), ...]
        if names is not None:
            self.names = names
        self.cagrilar = []

    def predict(self, goruntu, conf, imgsz, augment, verbose):
        self.cagrilar.append(
            {"sekil": goruntu.shape, "conf": conf, "imgsz": imgsz, "augment": augment})
        secilen = [k for k in self.kutular if k[4] >= conf]
        boxes = SimpleNamespace(
            xyxy=np.array([k[:4] for k in secilen], dtype=float).reshape(-1, 4),
            conf=np.array([k[4] for k in secilen], dtype=float),
            cls=np.array([k[5] for k in secilen], dtype=float),
        )
        return [SimpleNamespace(boxes=boxes)]


AYDINLIK = np.full((400, 600, 3), 150, dtype=np.uint8)


def tespitci(kutular, **kw):
    return YoloTespitci(model=SahteModel(kutular, kw.pop("names", None)), **kw)


def test_tahminler_rapora_donusur():
    t = tespitci([(10, 20, 110, 80, 0.9, 3), (300, 50, 320, 350, 0.6, 0)])
    rapor = t.tespit(AYDINLIK, "yol.jpg")
    assert isinstance(rapor, Rapor)
    assert (rapor.goruntu, rapor.genislik, rapor.yukseklik) == ("yol.jpg", 600, 400)
    assert [d.tur for d in rapor.tespitler] == [HasarTuru.CUKUR, HasarTuru.BOYUNA_CATLAK]
    cukur = rapor.tespitler[0]
    k = cukur.kutu
    assert (k.x, k.y, k.genislik, k.yukseklik) == (10, 20, 100, 60)
    assert cukur.guven == 0.9
    assert isinstance(cukur.siddet, Siddet)
    assert t.son_sure_ms is not None


def test_puana_gore_sirali():
    t = tespitci([(0, 0, 20, 20, 0.4, 0), (0, 0, 300, 300, 0.95, 3)], guven_esigi=0.25)
    puanlar = [d.puan for d in t.tespit(AYDINLIK).tespitler]
    assert puanlar == sorted(puanlar, reverse=True)


def test_guven_esigi_modele_iletilir():
    t = tespitci([(0, 0, 50, 50, 0.3, 1)], guven_esigi=0.5, imgsz=320, tta=False)
    assert t.tespit(AYDINLIK).tespitler == []
    assert t._model.cagrilar[0] == {"sekil": (400, 600, 3), "conf": 0.5, "imgsz": 320,
                                    "augment": False}


def test_varsayilan_uyarlamali_boyut_ve_tta():
    t = tespitci([])
    assert (t.guven_esigi, t.imgsz, t.tta) == (0.30, "oto", True)
    t.tespit(AYDINLIK)
    t.tespit(np.full((2035, 4040, 3), 150, dtype=np.uint8))
    assert [(c["imgsz"], c["augment"]) for c in t._model.cagrilar] == [(640, True), (1280, True)]


@pytest.mark.parametrize(
    ("genislik", "yukseklik", "beklenen"),
    [(512, 512, 640), (720, 720, 640), (1000, 600, 640), (1920, 1080, 960), (2400, 1350, 960),
     (4040, 2035, 1280), (1080, 4000, 1280)],
)
def test_uyarlamali_imgsz(genislik, yukseklik, beklenen):
    assert uyarlamali_imgsz(genislik, yukseklik) == beklenen


@pytest.mark.parametrize("imgsz", [0, 100, -32, "buyuk"])
def test_gecersiz_imgsz(imgsz):
    with pytest.raises(ValueError):
        tespitci([], imgsz=imgsz)


def test_model_sinif_adlarina_gore_esler():
    # Farklı sırayla eğitilmiş model: 0 = çukur
    t = tespitci([(0, 0, 50, 50, 0.9, 0)], names={0: "D40", 1: "D00", 2: "D10", 3: "D20"})
    assert t.tespit(AYDINLIK).tespitler[0].tur is HasarTuru.CUKUR


def test_ad_yoksa_rdd_sirasi():
    t = tespitci([(0, 0, 50, 50, 0.9, 2)])
    assert t.tespit(AYDINLIK).tespitler[0].tur is HasarTuru.TIMSAH_SIRTI


def test_tasan_ve_bozuk_kutular():
    t = tespitci([
        (-20, -10, 50, 40, 0.9, 1),     # sol üstten taşan
        (590, 10, 700, 50, 0.8, 1),     # sağdan taşan
        (100, 100, 100.4, 150, 0.9, 1),  # sıfır genişlikli
        (10, 10, 40, 40, 0.9, 9),       # bilinmeyen sınıf
    ])
    tespitler = t.tespit(AYDINLIK).tespitler
    assert len(tespitler) == 2  # sıfır genişlikli ve bilinmeyen sınıf atlandı
    for d in tespitler:
        assert d.kutu.x >= 0 and d.kutu.y >= 0 and d.kutu.x2 <= 600


@pytest.mark.parametrize("esik", [0, 1, -0.1, 1.5])
def test_gecersiz_guven_esigi(esik):
    with pytest.raises(ValueError):
        tespitci([], guven_esigi=esik)


def test_gri_goruntu_reddedilir():
    with pytest.raises(ValueError):
        tespitci([]).tespit(np.zeros((10, 10), dtype=np.uint8))


def test_model_dosyasi_yoksa_hata(tmp_path):
    with pytest.raises(FileNotFoundError):
        YoloTespitci(tmp_path / "yok.pt")


def test_karanlik_goruntude_kontrast_acilir():
    rng = np.random.default_rng(0)
    karanlik = rng.integers(20, 60, (100, 100, 3), dtype=np.uint8)
    assert karanlikta_kontrast_ac(karanlik).std() > karanlik.std()
    assert karanlikta_kontrast_ac(AYDINLIK) is AYDINLIK


def test_model_yolu_ortam_degiskeni(monkeypatch, tmp_path):
    hedef = tmp_path / "ozel.pt"
    monkeypatch.setenv("YOLHASAR_MODEL", str(hedef))
    assert model_yolu() == hedef
    assert yolo_kullanilabilir() is False  # dosya yok


def test_isaretle_kopya_uzerine_cizer():
    rapor = tespitci([(10, 60, 200, 160, 0.9, 3)]).tespit(AYDINLIK)
    cikti = isaretle(AYDINLIK, rapor)
    assert cikti.shape == AYDINLIK.shape
    assert not np.array_equal(cikti, AYDINLIK)
    assert (AYDINLIK == 150).all()


def test_dosyadan_yolo_tespit(tmp_path):
    girdi = tmp_path / "yol görüntüsü.jpg"
    kaydet(AYDINLIK, girdi)
    cikti = tmp_path / "c"
    rapor = dosyadan_yolo_tespit(girdi, cikti / "isaretli.png", cikti / "rapor.json",
                                 tespitci([(10, 60, 200, 160, 0.9, 3)]))
    assert (tmp_path / "c" / "isaretli.png").exists()
    kayitli = json.loads((tmp_path / "c" / "rapor.json").read_text(encoding="utf-8"))
    assert kayitli["tespitler"][0]["tur"] == "D40"
    assert rapor.konum is None


def test_cli_yontem_secenegi():
    args = argumanlari_olustur().parse_args(["yol.jpg", "--yontem", "yolo", "--guven", "0.4"])
    varsayilan = argumanlari_olustur().parse_args(["yol.jpg"])
    assert (varsayilan.guven, varsayilan.tta_yok) == (0.30, False)
    assert (args.yontem, args.guven) == ("yolo", 0.4)
    assert argumanlari_olustur().parse_args(["yol.jpg"]).yontem == "klasik"
