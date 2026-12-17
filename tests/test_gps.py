"""GPS modülü testleri."""

import pytest

from yolhasar.gps import _dereceye_cevir, gps_oku


def test_dereceye_cevir():
    sonuc = _dereceye_cevir((39, 54, 0))

    assert sonuc == pytest.approx(39.9)


def test_gps_bilgisi_olmayan_fotograf(tmp_path):
    from PIL import Image

    fotograf = tmp_path / "gps_yok.jpg"
    Image.new("RGB", (100, 100)).save(fotograf)

    sonuc = gps_oku(fotograf)

    assert sonuc is None

def test_gps_bilgisi_bulunan_fotograf(monkeypatch, tmp_path):
    from PIL import Image

    fotograf = tmp_path / "gps_var.jpg"
    Image.new("RGB", (100, 100)).save(fotograf)

    gps_verisi = {
        1: "N",
        2: (39, 54, 0),
        3: "E",
        4: (32, 48, 0),
    }

    class SahteExif:
        def get_ifd(self, etiket):
            return gps_verisi

    class SahteGoruntu:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def getexif(self):
            return SahteExif()

    monkeypatch.setattr(
        "yolhasar.gps.Image.open",
        lambda yol: SahteGoruntu()
    )

    sonuc = gps_oku(fotograf)

    assert sonuc is not None
    assert sonuc.enlem == pytest.approx(39.9)
    assert sonuc.boylam == pytest.approx(32.8)
