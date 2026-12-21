"""FastAPI uç noktalarının sözleşmeye (web/API_SOZLESMESI.md) uygunluğu.

Gerçek YOLO modeli yerine sabit tespit döndüren sahte bir model kullanılır.
"""

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from yolhasar.api import ModelYoneticisi, uygulama_olustur
from yolhasar.models import HasarTuru, Kutu, Rapor


class SahteModel:
    model_adi = "sahte.pt"

    def tespit(self, goruntu, goruntu_adi=""):
        y, g = goruntu.shape[:2]
        r = Rapor("", g, y)
        r.ekle(HasarTuru.CUKUR, Kutu(10, 10, 60, 40), 0.9)
        r.ekle(HasarTuru.BOYUNA_CATLAK, Kutu(100, 5, 6, 80), 0.5)
        return r


def _jpeg(g=160, y=120) -> bytes:
    ok, tampon = cv2.imencode(".jpg", np.full((y, g, 3), 90, np.uint8))
    assert ok
    return tampon.tobytes()


@pytest.fixture
def istemci(tmp_path):
    app = uygulama_olustur(tmp_path, ModelYoneticisi(SahteModel))
    return TestClient(app)


def _yukle(istemci, **form):
    return istemci.post(
        "/api/tespit", files={"dosya": ("yol 1.jpg", _jpeg(), "image/jpeg")}, data=form
    )


def test_saglik(istemci):
    assert istemci.get("/api/saglik").json() == {
        "durum": "ok",
        "yontemler": ["yolo"],
        "surum": "0.1.0",
    }


def test_model_yoksa_saglik_bos_ve_tespit_503(tmp_path):
    def yok():
        raise RuntimeError("model yok")

    c = TestClient(uygulama_olustur(tmp_path, ModelYoneticisi(yok)))
    assert c.get("/api/saglik").json()["yontemler"] == []
    r = _yukle(c)
    assert r.status_code == 503 and "hata" in r.json()
    assert list((tmp_path / "goruntuler").iterdir()) == []  # yarım kalan dosya silindi


def test_tespit_rapor_detay_doner(istemci):
    r = _yukle(istemci, enlem="39.92", boylam="32.85")
    assert r.status_code == 201
    d = r.json()
    assert d["dosya_adi"] == "yol_1.jpg"
    assert d["konum"] == {"enlem": 39.92, "boylam": 32.85}
    assert d["genislik"] == 160 and d["yukseklik"] == 120
    assert d["model"] == "sahte.pt" and d["yontem"] == "yolo"
    assert d["tespit_sayisi"] == 2 and d["tur_sayilari"] == {"D40": 1, "D00": 1}
    assert d["tespitler"][0]["tur"] == "D40"
    assert set(d["tespitler"][0]["kutu"]) == {"x", "y", "genislik", "yukseklik"}
    assert d["goruntu_url"] == f"/api/raporlar/{d['id']}/goruntu"


def test_konum_yoksa_null(istemci):
    assert _yukle(istemci).json()["konum"] is None


@pytest.mark.parametrize(
    "dosya,durum",
    [
        (("a.gif", b"GIF89a", "image/gif"), 415),
        (("a.jpg", b"", "image/jpeg"), 400),
        (("a.jpg", b"jpeg degil", "image/jpeg"), 400),
    ],
)
def test_gecersiz_yuklemeler(istemci, dosya, durum):
    r = istemci.post("/api/tespit", files={"dosya": dosya})
    assert r.status_code == durum
    assert isinstance(r.json()["hata"], str)


def test_dosya_alani_eksik(istemci):
    r = istemci.post("/api/tespit", data={"enlem": "1"})
    assert r.status_code == 400 and "hata" in r.json()


def test_gecersiz_konum(istemci):
    assert _yukle(istemci, enlem="abc", boylam="1").status_code == 400
    assert _yukle(istemci, enlem="95", boylam="1").status_code == 400


def test_buyuk_dosya_413(istemci, monkeypatch):
    import yolhasar.api.uygulama as u

    monkeypatch.setattr(u, "AZAMI_BOYUT", 100)
    c = TestClient(u.uygulama_olustur(istemci.app.state.goruntu_klasoru.parent / "b"))
    r = c.post("/api/tespit", files={"dosya": ("a.jpg", _jpeg(), "image/jpeg")})
    assert r.status_code == 413


def test_liste_detay_goruntu_silme(istemci):
    rid = _yukle(istemci).json()["id"]
    liste = istemci.get("/api/raporlar").json()
    assert liste["toplam"] == 1 and "tespitler" not in liste["raporlar"][0]
    assert istemci.get(f"/api/raporlar/{rid}").json()["id"] == rid
    g = istemci.get(f"/api/raporlar/{rid}/goruntu")
    assert g.status_code == 200 and g.headers["content-type"] == "image/jpeg"
    assert istemci.delete(f"/api/raporlar/{rid}").status_code == 204
    assert istemci.get(f"/api/raporlar/{rid}").status_code == 404
    assert istemci.delete(f"/api/raporlar/{rid}").json() == {"hata": "Rapor bulunamadı."}
    assert list(istemci.app.state.goruntu_klasoru.iterdir()) == []


def test_bilinmeyen_uc_ve_gecersiz_id(istemci):
    assert istemci.get("/api/yok").json() == {"hata": "Bulunamadı."}
    assert istemci.get("/api/raporlar/abc").status_code == 404


def test_oncelik_birlestirme(istemci):
    for _ in range(2):
        _yukle(istemci, enlem="39.92", boylam="32.85")
    _yukle(istemci, enlem="41.0", boylam="29.0")
    d = istemci.get("/api/oncelik").json()
    assert d["birlestirme_m"] == 25
    assert [s["rapor_sayisi"] for s in d["satirlar"]] == [2, 1]
    assert d["satirlar"][0]["sira"] == 1
    assert d["satirlar"][0]["dosyalar"] == ["yol_1.jpg", "yol_1.jpg"]
    ayri = istemci.get("/api/oncelik?birlestirme_m=0").json()
    assert len(ayri["satirlar"]) == 3


def test_oncelik_parametre_sinirlari(istemci):
    assert istemci.get("/api/oncelik?birlestirme_m=501").status_code == 400
    assert istemci.get("/api/oncelik?birlestirme_m=-1").status_code == 400
    assert istemci.get("/api/oncelik.csv?birlestirme_m=x").status_code == 400


def test_oncelik_csv(istemci):
    _yukle(istemci, enlem="39.92", boylam="32.85")
    r = istemci.get("/api/oncelik.csv")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"].startswith('attachment; filename="onarim_oncelik_')
    assert r.content.startswith(b"\xef\xbb\xbf")  # Excel için UTF-8 BOM
    assert b";" in r.content


def test_panel_sayfalari_sunulur_kaynak_kod_sunulmaz(istemci):
    for yol in ("/", "/index.html", "/yukle.html", "/rapor.html", "/oncelik.html"):
        r = istemci.get(yol)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"], yol
    assert istemci.get("/static/js/ortak.js").status_code == 200
    for gizli in ("/api.py", "/API_SOZLESMESI.md", "/static/../api.py"):
        assert istemci.get(gizli).status_code == 404, gizli


def test_cors_ortam_degiskeni(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLHASAR_CORS", "http://ornek.test")
    c = TestClient(uygulama_olustur(tmp_path, ModelYoneticisi(SahteModel)))
    r = c.get("/api/saglik", headers={"Origin": "http://ornek.test"})
    assert r.headers["access-control-allow-origin"] == "http://ornek.test"
