import cv2
import numpy as np
import pytest

from yolhasar import video
from yolhasar.models import HasarTuru, Konum, Kutu, Rapor


@pytest.fixture
def ornek_video(tmp_path):
    """10 FPS, 3 saniyelik (30 kare) sentetik video; kare parlaklığı indekse eşit × 8."""
    yol = tmp_path / "yol.avi"
    yazici = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 48))
    for i in range(30):
        yazici.write(np.full((48, 64, 3), i * 8, np.uint8))
    yazici.release()
    return yol


def test_video_mu():
    assert video.video_mu("a.MP4") and video.video_mu("x/y.mov")
    assert not video.video_mu("a.jpg")


def test_video_bilgisi(ornek_video):
    b = video.video_bilgisi(ornek_video)
    assert b.fps == pytest.approx(10)
    assert b.kare_sayisi == 30
    assert (b.genislik, b.yukseklik) == (64, 48)
    assert b.sure_sn == pytest.approx(3.0)


def test_saniyede_bir_kare(ornek_video):
    kareler = list(video.kare_ornekle(ornek_video, aralik_sn=1.0))
    assert [z for z, _ in kareler] == [0.0, 1.0, 2.0]
    # 10. karenin parlaklığı 80 civarında olmalı (MJPEG kaybı için tolerans)
    assert abs(kareler[1][1].mean() - 80) < 4


def test_yarim_saniye_ve_azami_kare(ornek_video):
    assert len(list(video.kare_ornekle(ornek_video, 0.5))) == 6
    assert len(list(video.kare_ornekle(ornek_video, 0.5, azami_kare=2))) == 2


def test_hatalar(tmp_path, ornek_video):
    with pytest.raises(ValueError):
        list(video.kare_ornekle(ornek_video, 0))
    with pytest.raises(ValueError):
        video.video_bilgisi(tmp_path / "yok.mp4")
    bozuk = tmp_path / "bozuk.mp4"
    bozuk.write_bytes(b"video degil")
    with pytest.raises(ValueError):
        list(video.kare_ornekle(bozuk))


def _desenli(boyut=(48, 64), adim=4) -> np.ndarray:
    kare = np.zeros((*boyut, 3), np.uint8)
    for x in range(0, boyut[1], adim * 2):
        kare[:, x : x + adim] = 255  # keskin dikey şeritler
    return kare


def test_netlik_keskin_ve_bulanik():
    keskin = _desenli()
    bulanik = cv2.GaussianBlur(keskin, (15, 15), 6)
    assert video.netlik(keskin) > video.netlik(bulanik)
    assert not video.bulanik_mi(keskin) and video.bulanik_mi(np.zeros((10, 10), np.uint8))


def test_netlik_cozunurlukten_bagimsiz():
    # Aynı sahne iki çözünürlükte: ölçüm 640 px'te yapıldığı için netlik yakın çıkar
    kucuk, buyuk = _desenli((480, 640), 8), _desenli((1440, 1920), 24)
    assert video.netlik(buyuk) == pytest.approx(video.netlik(kucuk), rel=0.25)


def test_bulanik_kareler_atlanir(tmp_path):
    """0-4: düz (bulanık), 5-9: desenli; 10-19 düz. Saniyede bir, eşikli örnekleme."""
    yol = tmp_path / "b.avi"
    yazici = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 48))
    for i in range(20):
        yazici.write(_desenli() if 5 <= i < 10 else np.full((48, 64, 3), 100, np.uint8))
    yazici.release()
    kareler = list(video.kare_ornekle(yol, 1.0, bulanik_esigi=40))
    assert [z for z, _ in kareler] == [0.5]  # 1. saniyede hiç net kare yok
    assert len(list(video.kare_ornekle(yol, 1.0))) == 2


class SahteTespitci:
    """Parlaklığı 100'den büyük karelerde bir çukur bulur."""

    model_adi = "sahte.pt"

    def tespit(self, goruntu, goruntu_adi=""):
        y, g = goruntu.shape[:2]
        r = Rapor(goruntu_adi, g, y)
        if goruntu.mean() > 100:
            r.ekle(HasarTuru.CUKUR, Kutu(5, 5, 20, 20), 0.8)
        return r


def test_videodan_tespit(ornek_video, tmp_path):
    cikti = tmp_path / "kareler"
    konum = Konum(39.9, 32.8)
    sonuclar = video.videodan_tespit(
        ornek_video,
        SahteTespitci(),
        aralik_sn=1.0,
        bulanik_esigi=None,
        cikti_klasoru=cikti,
        konum=konum,
    )
    assert [s.zaman_sn for s in sonuclar] == [0.0, 1.0, 2.0]
    # parlaklık 0, 80, 160 -> yalnız son karede hasar
    assert [len(s.rapor.tespitler) for s in sonuclar] == [0, 0, 1]
    son = sonuclar[-1]
    assert son.kare_yolu.is_file() and son.isaretli_yolu.is_file()
    assert son.rapor.goruntu == str(son.kare_yolu)
    assert son.rapor.konum == konum and son.rapor.model == "sahte.pt"
    assert sonuclar[0].kare_yolu is None and "@0.0s" in sonuclar[0].rapor.goruntu
    assert sorted(p.name for p in cikti.iterdir()) == [
        "yol_00002.0s.jpg",
        "yol_00002.0s_isaretli.jpg",
    ]
