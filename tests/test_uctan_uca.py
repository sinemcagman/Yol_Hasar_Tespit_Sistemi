"""Uçtan uca senaryolar: görüntü/video → tespit → veritabanı → API → öncelik raporu.

Bileşenler (CLI kayıt yolu, video, depo, API, öncelik) birlikte çalıştırılır. Model
yerine sahte tespitçi kullanılır; gerçek YOLOv8 testi model ve ultralytics varsa koşar.
"""

from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from yolhasar import cli, video
from yolhasar.api import ModelYoneticisi, uygulama_olustur
from yolhasar.ml import yolo_kullanilabilir
from yolhasar.models import HasarTuru, Konum, Kutu, Rapor
from yolhasar.storage import database

ANKARA = Konum(39.9208, 32.8541)
ORNEK = Path(__file__).resolve().parents[1] / "yapay_zeka/degerlendirme/karsilastirma/ornekler"


class SahteModel:
    """Parlak karelerde çukur, diğerlerinde ince çatlak bulur."""

    model_adi = "sahte.pt"

    def tespit(self, goruntu, goruntu_adi=""):
        y, g = goruntu.shape[:2]
        r = Rapor(goruntu_adi, g, y)
        if goruntu.mean() > 120:
            r.ekle(HasarTuru.CUKUR, Kutu(g * 0.2, y * 0.2, g * 0.4, y * 0.4), 0.9)
        else:
            r.ekle(HasarTuru.BOYUNA_CATLAK, Kutu(5, 5, 4, y * 0.5), 0.5)
        return r


def _jpeg(parlaklik: int) -> bytes:
    kare = np.full((240, 320, 3), parlaklik, np.uint8)
    kare[::8] = 255 - parlaklik  # biraz doku
    return cv2.imencode(".jpg", kare)[1].tobytes()


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    """API ve CLI aynı veritabanını kullanır (gerçek kurulumdaki gibi)."""
    veri = tmp_path / "veri"
    monkeypatch.setattr(database, "VERITABANI_YOLU", veri / "yolhasar.db")
    monkeypatch.setattr(
        cli, "baglanti_olustur", lambda: database.baglanti_olustur(veri / "yolhasar.db")
    )
    istemci = TestClient(uygulama_olustur(veri, ModelYoneticisi(SahteModel)))
    return istemci, tmp_path


def test_panel_akisi_yukle_incele_onceliklendir_sil(ortam):
    istemci, _ = ortam
    assert istemci.get("/api/saglik").json()["yontemler"] == ["yolo"]

    # Aynı noktadan iki fotoğraf (biri çukur), uzak bir noktadan bir çatlak
    form = {"enlem": str(ANKARA.enlem), "boylam": str(ANKARA.boylam)}
    a = istemci.post("/api/tespit", files={"dosya": ("a.jpg", _jpeg(200), "image/jpeg")}, data=form)
    b = istemci.post("/api/tespit", files={"dosya": ("b.jpg", _jpeg(60), "image/jpeg")}, data=form)
    c = istemci.post(
        "/api/tespit",
        files={"dosya": ("c.jpg", _jpeg(60), "image/jpeg")},
        data={"enlem": "41.0082", "boylam": "28.9784"},
    )
    assert {a.status_code, b.status_code, c.status_code} == {201}

    # Harita listesi ve detay sayfası
    liste = istemci.get("/api/raporlar").json()
    assert liste["toplam"] == 3
    detay = istemci.get(a.json()["goruntu_url"].rsplit("/", 1)[0]).json()
    assert detay["tespitler"][0]["tur"] == "D40"
    assert istemci.get(a.json()["goruntu_url"]).content == _jpeg(200)

    # Öncelik: Ankara'daki iki rapor birleşir ve çukur yüzünden en üstte olur
    oncelik = istemci.get("/api/oncelik").json()["satirlar"]
    assert len(oncelik) == 2
    ilk = oncelik[0]
    assert sorted(ilk["rapor_idleri"]) == sorted([a.json()["id"], b.json()["id"]])
    assert ilk["baskin_tur"] == "D40" and ilk["oncelik_puani"] > oncelik[1]["oncelik_puani"]
    csv = istemci.get("/api/oncelik.csv").content.decode("utf-8-sig")
    assert len(csv.strip().splitlines()) == 3  # başlık + 2 satır

    # Onarılan noktayı silince öncelik listesinden düşer
    for r in (a, b):
        assert istemci.delete(f"/api/raporlar/{r.json()['id']}").status_code == 204
    kalan = istemci.get("/api/oncelik").json()["satirlar"]
    assert [s["rapor_idleri"] for s in kalan] == [[c.json()["id"]]]


def test_video_cli_kaydi_panelde_gorunur(ortam):
    istemci, tmp = ortam
    yol = tmp / "arac_kamerasi.avi"
    yazici = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for i in range(30):
        kare = np.full((240, 320, 3), 200 if i >= 20 else 60, np.uint8)
        kare[::8] = 30
        yazici.write(kare)
    yazici.release()

    sonuclar = video.videodan_tespit(
        yol, SahteModel(), aralik_sn=1.0, cikti_klasoru=tmp / "kareler", konum=ANKARA
    )
    idler = cli._veritabanina_yaz([s.rapor for s in sonuclar if s.rapor.tespitler])
    assert len(idler) == 3

    raporlar = istemci.get("/api/raporlar").json()["raporlar"]
    assert {r["dosya_adi"] for r in raporlar} == {
        "arac_kamerasi_00000.0s.jpg",
        "arac_kamerasi_00001.0s.jpg",
        "arac_kamerasi_00002.0s.jpg",
    }
    son = max(raporlar, key=lambda r: r["en_yuksek_puan"])
    assert son["tur_sayilari"] == {"D40": 1}
    assert istemci.get(son["goruntu_url"]).status_code == 200  # kare dosyası panelde açılır

    # CLI kaydını API'den silmek kullanıcının kare dosyasını silmez
    assert istemci.delete(f"/api/raporlar/{son['id']}").status_code == 204
    assert (tmp / "kareler" / "arac_kamerasi_00002.0s.jpg").is_file()

    # Üç kare aynı konumda: öncelik listesinde tek satır
    assert len(istemci.get("/api/oncelik").json()["satirlar"]) == 1


@pytest.mark.skipif(not yolo_kullanilabilir(), reason="ultralytics veya model dosyası yok")
def test_gercek_model_ile_cukur_tespiti(tmp_path):
    """Eğitilmiş YOLOv8 modeli, RDD2022'den çukurlu bir örnekte çukur bulmalı."""
    istemci = TestClient(uygulama_olustur(tmp_path))
    veri = (ORNEK / "India_000440.jpg").read_bytes()
    r = istemci.post("/api/tespit", files={"dosya": ("india.jpg", veri, "image/jpeg")})
    assert r.status_code == 201
    d = r.json()
    assert d["model"] == "yolov8s_rdd2_best.pt"
    assert d["tur_sayilari"].get("D40", 0) >= 1
    assert d["en_yuksek_siddet"] in {"yuksek", "kritik"}
