"""Komut satırı arayüzü testleri."""

import pytest

from yolhasar.cli import argumanlari_olustur


def test_cli_varsayilan_degerler():
    args = argumanlari_olustur().parse_args(["yol.jpg"])

    assert args.guven == 0.30
    assert args.tta_yok is False
    assert args.model is None
    assert args.kaydet is False


def test_cli_guven_ve_tta_secenekleri():
    args = argumanlari_olustur().parse_args(
        ["yol.jpg", "--guven", "0.4", "--tta-yok"]
    )

    assert args.guven == 0.4
    assert args.tta_yok is True


def test_cli_klasik_yontem_artik_yok():
    with pytest.raises(SystemExit):
        argumanlari_olustur().parse_args(["yol.jpg", "--yontem", "klasik"])


def test_cli_model_secenegi():
    args = argumanlari_olustur().parse_args(
        ["yol.jpg", "--model", "best.pt"]
    )

    assert args.model == "best.pt"


def test_cli_veritabani_kayit_secenegi():
    args = argumanlari_olustur().parse_args(
        ["yol.jpg", "--kaydet"]
    )

    assert args.kaydet is True


def test_cli_video_secenekleri():
    args = argumanlari_olustur().parse_args(
        ["yol.mp4", "--aralik", "0.5", "--enlem", "39.9", "--boylam", "32.8"]
    )

    assert args.aralik == 0.5
    assert (args.enlem, args.boylam) == (39.9, 32.8)
    assert args.kare_klasoru == "ciktilar/kareler"
    assert args.bulanik_esigi > 0
