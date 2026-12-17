import csv
import io

import pytest

from yolhasar.models import HasarTuru, Konum, Kutu, Rapor
from yolhasar.oncelik import (
    csv_metni,
    csv_yaz,
    konuma_gore_grupla,
    oncelik_listesi,
    oncelik_puani,
    oncelik_seviyesi,
)
from yolhasar.storage import database as db


def kayit(rid, konum=None, tespitler=(), tarih="2026-12-17 10:00:00"):
    return {
        "rapor": {
            "id": rid,
            "goruntu": f"/veri/r{rid}.jpg",
            "enlem": konum[0] if konum else None,
            "boylam": konum[1] if konum else None,
            "olusturma_tarihi": tarih,
        },
        "tespitler": [{"tur": t, "puan": p, "siddet": s} for t, p, s in tespitler],
    }


KIZILAY = (39.92077, 32.85411)
KIZILAY_15M = (39.92090, 32.85417)  # ~15 m kuzey
ULUS = (39.94180, 32.85440)  # ~2.3 km


class TestPuan:
    def test_bos_liste_sifir(self):
        assert oncelik_puani([]) == 0.0

    def test_tek_tespit_en_yuksek_puan(self):
        assert oncelik_puani([62.0]) == 62.0

    def test_ek_tespitler_yuzde_bes_artirir(self):
        assert oncelik_puani([60.0, 10.0, 10.0]) == pytest.approx(66.0)

    def test_artis_tavani_yuzde_yirmi_bes(self):
        assert oncelik_puani([40.0] + [1.0] * 20) == pytest.approx(50.0)

    def test_yuzu_gecmez(self):
        assert oncelik_puani([95.0, 90.0, 90.0]) == 100.0

    @pytest.mark.parametrize(
        ("puan", "seviye", "sure"),
        [(80, "acil", "24 saat"), (75, "acil", "24 saat"), (74.99, "yuksek", "1 hafta"),
         (50, "yuksek", "1 hafta"), (30, "orta", "1 ay"), (0, "dusuk", "Planlı bakım")],
    )
    def test_seviyeler(self, puan, seviye, sure):
        assert oncelik_seviyesi(puan) == (seviye, sure)


class TestGruplama:
    def test_yakin_raporlar_birlesir(self):
        gruplar = konuma_gore_grupla([kayit(1, KIZILAY), kayit(2, KIZILAY_15M), kayit(3, ULUS)], 25)
        assert sorted(len(g) for g in gruplar) == [1, 2]

    def test_esik_sifirsa_birlesmez(self):
        assert len(konuma_gore_grupla([kayit(1, KIZILAY), kayit(2, KIZILAY)], 0)) == 2

    def test_konumsuzlar_ayri_kalir(self):
        assert len(konuma_gore_grupla([kayit(1), kayit(2), kayit(3, KIZILAY)], 1000)) == 3

    def test_zincirleme_birlesme(self):
        a, b, c = (39.9200, 32.85), (39.92018, 32.85), (39.92036, 32.85)  # ~20 m aralık
        assert len(konuma_gore_grupla([kayit(1, a), kayit(2, b), kayit(3, c)], 25)) == 1


class TestListe:
    def ornek(self):
        return [
            kayit(1, KIZILAY, [("D40", 82.5, "kritik"), ("D00", 20.0, "dusuk")],
                  "2026-12-16 09:00:00"),
            kayit(2, KIZILAY_15M, [("D00", 30.0, "orta")], "2026-12-17 08:00:00"),
            kayit(3, ULUS, [("D10", 55.0, "yuksek")]),
            kayit(4, None, [("D20", 40.0, "orta")]),
            kayit(5, (39.90, 32.80), []),
        ]

    def test_siralama_ve_birlestirme(self):
        satirlar = oncelik_listesi(self.ornek())
        assert [s.rapor_idleri for s in satirlar] == [[1, 2], [3], [4]]
        assert [s.sira for s in satirlar] == [1, 2, 3]

    def test_grup_ozeti(self):
        ilk = oncelik_listesi(self.ornek())[0]
        assert ilk.tespit_sayisi == 3
        assert ilk.rapor_sayisi == 2
        assert ilk.en_yuksek_puan == 82.5
        assert ilk.en_yuksek_siddet == "kritik"
        assert ilk.oncelik_puani == pytest.approx(90.75)
        assert ilk.oncelik == "acil"
        assert ilk.son_tarih == "2026-12-17T08:00:00"
        assert ilk.tur_sayilari == {"D00": 2, "D40": 1}
        assert ilk.konum.enlem == pytest.approx((KIZILAY[0] + KIZILAY_15M[0]) / 2)

    def test_baskin_tur_esitlikte_riskli_olan(self):
        satir = oncelik_listesi([kayit(1, None, [("D00", 30, "orta"), ("D40", 20, "dusuk")])])[0]
        assert satir.baskin_tur == "D40"

    def test_hasarsizlar_istege_bagli(self):
        assert len(oncelik_listesi(self.ornek())) == 3
        assert len(oncelik_listesi(self.ornek(), hasarsizlari_dahil_et=True)) == 4

    def test_esit_puanda_tespit_sayisi_sonra_tarih(self):
        satirlar = oncelik_listesi(
            [
                kayit(1, None, [("D10", 50, "yuksek")], "2026-12-10 10:00:00"),
                kayit(2, None, [("D10", 50, "yuksek")], "2026-12-15 10:00:00"),
            ]
        )
        assert [s.rapor_idleri[0] for s in satirlar] == [2, 1]

    def test_sozluk_json_uyumlu(self):
        d = oncelik_listesi(self.ornek())[0].sozluk()
        assert d["konum"].keys() == {"enlem", "boylam"}
        assert d["rapor_sayisi"] == 2
        assert d["dosyalar"] == ["r1.jpg", "r2.jpg"]

    def test_veritabani_kayitlariyla_calisir(self, tmp_path):
        baglanti = db.baglanti_olustur(tmp_path / "t.db")
        db.tablolari_olustur(baglanti)
        rapor = Rapor("yol.jpg", 1000, 1000, Konum(*KIZILAY))
        rapor.ekle(HasarTuru.CUKUR, Kutu(100, 100, 300, 300), 0.9)
        rid = db.rapor_kaydet(baglanti, rapor)
        satirlar = oncelik_listesi([db.rapor_getir(baglanti, rid)])
        assert satirlar[0].rapor_idleri == [rid]
        assert satirlar[0].baskin_tur == "D40"
        baglanti.close()


class TestCsv:
    def test_excel_uyumlu_bicim(self):
        metin = csv_metni(oncelik_listesi(TestListe().ornek()))
        assert metin.startswith("\ufeff")
        satirlar = list(csv.reader(io.StringIO(metin.lstrip("\ufeff")), delimiter=";"))
        assert satirlar[0][0] == "Sıra"
        assert len(satirlar) == 4
        ilk = dict(zip(satirlar[0], satirlar[1], strict=True))
        assert ilk["Öncelik"] == "Acil"
        assert ilk["Öncelik puanı"] == "90,75"
        assert ilk["Baskın hasar"] == "Boyuna çatlak"
        assert ilk["Rapor ID'leri"] == "1 2"
        assert "Çukur ×1" in ilk["Hasar dağılımı"]

    def test_konumsuz_satir_bos_koordinat(self):
        metin = csv_metni(oncelik_listesi([kayit(4, None, [("D20", 40.0, "orta")])]))
        satir = list(csv.reader(io.StringIO(metin.lstrip("\ufeff")), delimiter=";"))[1]
        assert satir[4] == "" and satir[5] == ""

    def test_dosyaya_yazar(self, tmp_path):
        yol = csv_yaz(oncelik_listesi(TestListe().ornek()), tmp_path / "alt" / "rapor.csv")
        assert yol.read_bytes().startswith(b"\xef\xbb\xbf")
