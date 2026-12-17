import sqlite3

import pytest

from yolhasar.models import HasarTuru, Kutu, Rapor, Siddet
from yolhasar.storage.database import (
    baglanti_olustur,
    hasarlari_listele,
    rapor_getir,
    rapor_kaydet,
    rapor_listesi,
    rapor_nesnesi,
    tablolari_olustur,
)


def test_veritabani_baglantisi_olusturur(tmp_path):
    veritabani = tmp_path / "test.db"

    baglanti = baglanti_olustur(veritabani)

    assert isinstance(baglanti, sqlite3.Connection)
    assert veritabani.exists()

    baglanti.close()


def test_baglanti_satir_isimlerini_destekler(tmp_path):
    veritabani = tmp_path / "test.db"

    baglanti = baglanti_olustur(veritabani)

    baglanti.execute("CREATE TABLE test (id INTEGER, isim TEXT)")
    baglanti.execute("INSERT INTO test VALUES (1, 'Deneme')")

    sonuc = baglanti.execute("SELECT * FROM test").fetchone()

    assert sonuc["isim"] == "Deneme"

    baglanti.close()




def test_tablolari_olusturur(tmp_path):
    veritabani = tmp_path / "test.db"

    baglanti = baglanti_olustur(veritabani)

    tablolari_olustur(baglanti)

    tablolar = baglanti.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()

    tablo_isimleri = [satir["name"] for satir in tablolar]

    assert "raporlar" in tablo_isimleri
    assert "tespitler" in tablo_isimleri

    baglanti.close()

def test_raporu_veritabanina_kaydeder(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="test.jpg",
        genislik=640,
        yukseklik=480,
    )

    rapor_id = rapor_kaydet(baglanti, rapor)

    sonuc = baglanti.execute(
        "SELECT * FROM raporlar WHERE id = ?",
        (rapor_id,),
    ).fetchone()

    assert sonuc is not None
    assert sonuc["goruntu"] == "test.jpg"

    baglanti.close()

def test_raporun_tespitlerini_kaydeder(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="yol.jpg",
        genislik=640,
        yukseklik=480,
    )

    rapor.ekle(
    HasarTuru.BOYUNA_CATLAK,
    Kutu(x=10, y=20, genislik=50, yukseklik=30),
    0.90,
    )

    rapor_id = rapor_kaydet(baglanti, rapor)

    sonuc = baglanti.execute(
        "SELECT * FROM tespitler WHERE rapor_id = ?",
        (rapor_id,),
    ).fetchone()

    assert sonuc is not None
    assert sonuc["tur"] == HasarTuru.BOYUNA_CATLAK.value
    assert sonuc["guven"] == 0.90
    assert sonuc["siddet"] == Siddet.DUSUK.value

    baglanti.close()

def test_raporlari_listeler(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="yol.jpg",
        genislik=640,
        yukseklik=480,
    )

    rapor_kaydet(baglanti, rapor)

    sonuc = rapor_listesi(baglanti)

    assert len(sonuc) == 1
    assert sonuc[0]["goruntu"] == "yol.jpg"

    baglanti.close()

def test_rapor_detaylarini_getirir(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="yol.jpg",
        genislik=640,
        yukseklik=480,
    )

    rapor.ekle(
        HasarTuru.BOYUNA_CATLAK,
        Kutu(x=10, y=20, genislik=50, yukseklik=30),
        0.90,
    )

    rapor_id = rapor_kaydet(baglanti, rapor)
    sonuc = rapor_getir(baglanti, rapor_id)

    assert sonuc is not None
    assert sonuc["rapor"]["goruntu"] == "yol.jpg"
    assert len(sonuc["tespitler"]) == 1
    assert sonuc["tespitler"][0]["tur"] == "D00"

    baglanti.close()

def test_rapor_silinince_tespitleri_de_silinir(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="yol.jpg",
        genislik=640,
        yukseklik=480,
    )

    rapor.ekle(
        HasarTuru.BOYUNA_CATLAK,
        Kutu(x=10, y=20, genislik=50, yukseklik=30),
        0.90,
    )

    rapor_id = rapor_kaydet(baglanti, rapor)

    baglanti.execute(
        "DELETE FROM raporlar WHERE id = ?",
        (rapor_id,),
    )

    kalan = baglanti.execute(
        "SELECT * FROM tespitler WHERE rapor_id = ?",
        (rapor_id,),
    ).fetchall()

    assert len(kalan) == 0

    baglanti.close()

def test_rapor_nesnesi_olusturur(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    rapor = Rapor(
        goruntu="yol.jpg",
        genislik=640,
        yukseklik=480,
        yontem="yolo",
        model="best.pt",
    )

    rapor.ekle(
        HasarTuru.CUKUR,
        Kutu(x=10, y=20, genislik=50, yukseklik=30),
        0.90,
    )

    rapor_id = rapor_kaydet(baglanti, rapor)
    sonuc = rapor_nesnesi(baglanti, rapor_id)

    assert isinstance(sonuc, Rapor)
    assert sonuc.goruntu == "yol.jpg"
    assert sonuc.yontem == "yolo"
    assert sonuc.model == "best.pt"
    assert len(sonuc.tespitler) == 1
    assert sonuc.tespitler[0].tur == HasarTuru.CUKUR
    assert sonuc.tespitler[0].guven == 0.90

    baglanti.close()

def test_hasarlari_yonteme_gore_filtreler(tmp_path):
    veritabani = tmp_path / "test.db"
    baglanti = baglanti_olustur(veritabani)
    tablolari_olustur(baglanti)

    klasik = Rapor(
        goruntu="klasik.jpg",
        genislik=640,
        yukseklik=480,
        yontem="klasik",
    )

    yolo = Rapor(
        goruntu="yolo.jpg",
        genislik=640,
        yukseklik=480,
        yontem="yolo",
    )

    klasik.ekle(
        HasarTuru.CUKUR,
        Kutu(10, 20, 50, 30),
        0.90,
    )

    yolo.ekle(
        HasarTuru.CUKUR,
        Kutu(10, 20, 50, 30),
        0.90,
    )

    rapor_kaydet(baglanti, klasik)
    rapor_kaydet(baglanti, yolo)

    sonuc = hasarlari_listele(baglanti, yontem="yolo")

    assert len(sonuc) == 1
    assert sonuc[0]["goruntu"] == "yolo.jpg"

    baglanti.close()


def test_hasar_listesi_gecersiz_filtreleri_reddeder(tmp_path):
    baglanti = baglanti_olustur(tmp_path / "test.db")
    tablolari_olustur(baglanti)

    with pytest.raises(ValueError):
        hasarlari_listele(baglanti, yontem="klasik")
    with pytest.raises(ValueError):
        hasarlari_listele(baglanti, min_siddet="cok")

    baglanti.close()


def test_hasarlari_siddete_gore_filtreler(tmp_path):
    baglanti = baglanti_olustur(tmp_path / "test.db")
    tablolari_olustur(baglanti)
    rapor = Rapor("yol.jpg", 640, 480)
    rapor.ekle(HasarTuru.CUKUR, Kutu(0, 0, 400, 300), 0.95)
    rapor.ekle(HasarTuru.BOYUNA_CATLAK, Kutu(0, 0, 10, 10), 0.30)
    rapor_kaydet(baglanti, rapor)

    hepsi = hasarlari_listele(baglanti)
    agirlar = hasarlari_listele(baglanti, min_siddet="yuksek")

    assert len(hepsi) == 2
    assert [s["tur"] for s in agirlar] == ["D40"]
    assert hepsi[0]["puan"] >= hepsi[1]["puan"]

    baglanti.close()


def test_yeni_tabloda_varsayilan_yontem_yolo(tmp_path):
    baglanti = baglanti_olustur(tmp_path / "test.db")
    tablolari_olustur(baglanti)
    baglanti.execute("INSERT INTO raporlar (goruntu, genislik, yukseklik) VALUES ('a.jpg', 1, 1)")

    assert baglanti.execute("SELECT yontem FROM raporlar").fetchone()["yontem"] == "yolo"

    baglanti.close()
