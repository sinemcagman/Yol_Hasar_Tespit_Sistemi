import pytest

from yolhasar.ml.karsilastirma import (
    GercekKutu,
    Sayac,
    YontemSonucu,
    eslestir,
    markdown_tablo,
    ornekleri_bul,
    sonuca_ekle,
    voc_oku,
    yolo_txt_oku,
)
from yolhasar.models import HasarTuru, Kutu

C, B = HasarTuru.CUKUR, HasarTuru.BOYUNA_CATLAK

VOC = """<annotation><size><width>600</width><height>600</height></size>
<object><name>D40</name><bndbox><xmin>10</xmin><ymin>20</ymin><xmax>110</xmax><ymax>80</ymax></bndbox></object>
<object><name>Repair</name><bndbox><xmin>0</xmin><ymin>0</ymin><xmax>50</xmax><ymax>50</ymax></bndbox></object>
<object><name>d00</name><bndbox><xmin>200</xmin><ymin>10</ymin><xmax>220</xmax><ymax>300</ymax></bndbox></object>
<object><name>D10</name><bndbox><xmin>5</xmin><ymin>5</ymin><xmax>6</xmax><ymax>90</ymax></bndbox></object>
</annotation>"""


def g(tur, x1, y1, x2, y2):
    return GercekKutu(tur, Kutu.koselerden(x1, y1, x2, y2))


def t(tur, x1, y1, x2, y2, guven=0.9):
    return (tur, Kutu.koselerden(x1, y1, x2, y2), guven)


class TestEtiketOkuma:
    def test_voc_yalniz_dort_sinif_ve_anlamli_kutular(self, tmp_path):
        xml = tmp_path / "a.xml"
        xml.write_text(VOC, encoding="utf-8")
        kutular = voc_oku(xml)
        assert [k.tur for k in kutular] == [C, B]
        assert kutular[0].kutu == Kutu(10, 20, 100, 60)

    def test_yolo_txt(self, tmp_path):
        txt = tmp_path / "a.txt"
        txt.write_text("3 0.5 0.5 0.2 0.1\n0 0.1 0.1 0 0.1\nbozuk satir\n", encoding="utf-8")
        kutular = yolo_txt_oku(txt, 1000, 500)
        assert len(kutular) == 1
        assert kutular[0].tur is C
        assert kutular[0].kutu == pytest.approx(Kutu(400, 225, 200, 50))

    def test_yolo_txt_yoksa_bos(self, tmp_path):
        assert yolo_txt_oku(tmp_path / "yok.txt", 10, 10) == []

    def test_ornekleri_bul_voc_duzeni(self, tmp_path):
        (tmp_path / "a.jpg").write_bytes(b"")
        (tmp_path / "a.xml").write_text(VOC, encoding="utf-8")
        (tmp_path / "b.jpg").write_bytes(b"")  # etiketsiz -> hasarsız
        ornekler = ornekleri_bul(tmp_path)
        assert [o[0].name for o in ornekler] == ["a.jpg", "b.jpg"]
        assert len(ornekler[0][1](600, 600)) == 2
        assert ornekler[1][1](600, 600) == []

    def test_ornekleri_bul_yolo_duzeni(self, tmp_path):
        (tmp_path / "images" / "val").mkdir(parents=True)
        (tmp_path / "labels" / "val").mkdir(parents=True)
        (tmp_path / "images" / "val" / "x.jpg").write_bytes(b"")
        (tmp_path / "labels" / "val" / "x.txt").write_text("1 0.5 0.5 0.5 0.5", encoding="utf-8")
        (yol, oku), = ornekleri_bul(tmp_path)
        assert yol.name == "x.jpg"
        assert oku(100, 100)[0].tur is HasarTuru.ENINE_CATLAK


class TestEslestirme:
    def test_tam_eslesme(self):
        assert eslestir([t(C, 0, 0, 100, 100)], [g(C, 0, 0, 100, 100)]) == (1, 0, 0)

    def test_dusuk_iou_eslesmez(self):
        assert eslestir([t(C, 0, 0, 100, 100)], [g(C, 60, 60, 160, 160)]) == (0, 1, 1)

    def test_sinif_farkliysa_eslesmez_ama_sinifsiz_eslesir(self):
        assert eslestir([t(B, 0, 0, 100, 100)], [g(C, 0, 0, 100, 100)]) == (0, 1, 1)
        assert eslestir([t(B, 0, 0, 100, 100)], [g(C, 0, 0, 100, 100)],
                        sinif_gerekli=False) == (1, 0, 0)

    def test_bir_gercek_kutu_tek_tahminle_eslesir(self):
        tahminler = [t(C, 0, 0, 100, 100, 0.9), t(C, 2, 2, 100, 100, 0.8)]
        assert eslestir(tahminler, [g(C, 0, 0, 100, 100)]) == (1, 1, 0)

    def test_guvenli_tahmin_once_eslesir(self):
        # Düşük güvenli tahmin daha iyi örtüşse de önce yüksek güvenli olan eşleşir
        tahminler = [t(C, 0, 0, 100, 100, 0.3), t(C, 10, 10, 100, 100, 0.9)]
        gercekler = [g(C, 0, 0, 100, 100)]
        assert eslestir(tahminler, gercekler) == (1, 1, 0)

    def test_bos_listeler(self):
        assert eslestir([], []) == (0, 0, 0)
        assert eslestir([], [g(C, 0, 0, 10, 10)]) == (0, 0, 1)


class TestSonuc:
    def test_sayac_metrikleri(self):
        s = Sayac(dogru=6, yanlis=2, kacan=4)
        assert (s.precision, s.recall) == (0.75, 0.6)
        assert s.f1 == pytest.approx(2 * 0.75 * 0.6 / 1.35)
        assert Sayac().f1 == 0.0

    def test_sonuca_ekle_ve_sozluk(self):
        s = YontemSonucu("YOLO")
        sonuca_ekle(s, [t(C, 0, 0, 100, 100), t(B, 300, 0, 320, 200)],
                    [g(C, 0, 0, 100, 100), g(B, 500, 0, 520, 200)], 12.0)
        sonuca_ekle(s, [], [], 8.0)  # hasarsız görüntü, doğru boş tahmin
        d = s.sozluk()
        assert d["genel"] == {"tp": 1, "fp": 1, "fn": 1, "precision": 0.5, "recall": 0.5,
                              "f1": 0.5}
        assert d["sinif_bazinda"]["D40"]["tp"] == 1
        assert d["sinif_bazinda"]["D00"]["fn"] == 1
        assert d["goruntu_duzeyi_dogruluk"] == 1.0
        assert d["ortalama_ms"] == 10.0

    def test_markdown_tablo(self):
        a, b = YontemSonucu("Klasik"), YontemSonucu("YOLOv8")
        sonuca_ekle(b, [t(C, 0, 0, 10, 10)], [g(C, 0, 0, 10, 10)], 5.0)
        metin = markdown_tablo([a, b])
        assert "| YOLOv8 | 1.000 | 1.000 | 1.000 |" in metin
        assert "| D40 Çukur | 0.000 | 1.000 |" in metin
