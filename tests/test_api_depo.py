from pathlib import Path

from yolhasar.api.depo import Depo, guvenli_ad, rapor_json, yerel_saat
from yolhasar.models import HasarTuru, Konum, Kutu, Rapor


def _rapor(goruntu: str, konum: Konum | None = None) -> Rapor:
    r = Rapor(goruntu, 640, 480, konum=konum)
    r.ekle(HasarTuru.BOYUNA_CATLAK, Kutu(10, 10, 8, 120), 0.7)
    r.ekle(HasarTuru.CUKUR, Kutu(300, 200, 150, 120), 0.9)
    r.model = "model.pt"
    return r


def test_guvenli_ad():
    assert guvenli_ad("C:\\a\\b\\yol foto.jpg") == "yol_foto.jpg"
    assert guvenli_ad("../../etc/passwd") == "passwd"
    assert guvenli_ad("") == "goruntu"


def test_yerel_saat_bicimi():
    assert len(yerel_saat("2026-12-17 14:05:00")) == 19


def test_kaydet_getir_listele(tmp_path):
    depo = Depo(tmp_path / "a.db")
    rid = depo.kaydet(_rapor("x/1.jpg", Konum(39.9, 32.8)), "IMG_1.jpg")
    detay = depo.getir(rid)
    assert detay["dosya_adi"] == "IMG_1.jpg"
    assert detay["konum"] == {"enlem": 39.9, "boylam": 32.8}
    assert detay["tur_sayilari"] == {"D00": 1, "D40": 1}
    assert detay["tespitler"][0]["tur"] == "D40"  # puana göre azalan
    assert detay["en_yuksek_siddet"] == detay["tespitler"][0]["siddet"]
    assert detay["model"] == "model.pt"
    ozet = depo.listele()
    assert len(ozet) == 1 and "tespitler" not in ozet[0]
    assert depo.getir(999) is None


def test_konumsuz_ve_tespitsiz():
    kayit = {
        "rapor": {
            "id": 1,
            "goruntu": "a/b.png",
            "genislik": 2,
            "yukseklik": 2,
            "enlem": None,
            "boylam": None,
            "olusturma_tarihi": "2026-12-17 10:00:00",
            "yontem": "yolo",
            "model": None,
        },
        "tespitler": [],
    }
    j = rapor_json(kayit, None, detay=True)
    assert j["konum"] is None and j["dosya_adi"] == "b.png"
    assert j["en_yuksek_siddet"] is None and j["en_yuksek_puan"] is None
    assert j["tespitler"] == [] and j["tur_sayilari"] == {}


def test_sil_yalnizca_kendi_klasorundeki_goruntuyu_siler(tmp_path):
    klasor = tmp_path / "goruntuler"
    klasor.mkdir()
    ic = klasor / "1.jpg"
    dis = tmp_path / "kullanici.jpg"
    ic.write_bytes(b"x")
    dis.write_bytes(b"x")
    depo = Depo(tmp_path / "a.db")
    r1 = depo.kaydet(_rapor(str(ic)), "1.jpg")
    r2 = depo.kaydet(_rapor(str(dis)), "k.jpg")
    assert depo.sil(r1, klasor) and not ic.exists()
    assert depo.sil(r2, klasor) and dis.exists()
    assert not depo.sil(r1, klasor)
    assert depo.listele() == []


def test_kayitlar_ve_dosya_adlari(tmp_path):
    depo = Depo(Path(tmp_path) / "a.db")
    rid = depo.kaydet(_rapor("1.jpg"), "orijinal.jpg")
    assert depo.dosya_adlari() == {rid: "orijinal.jpg"}
    assert "T" in depo.kayitlar()[0]["rapor"]["olusturma_tarihi"]
