import cv2
import numpy as np
import pytest

from yolhasar import video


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
