"""Komut satırı arayüzü testleri."""

from yolhasar.cli import argumanlari_olustur


def test_cli_varsayilan_degerler():
    args = argumanlari_olustur().parse_args(["yol.jpg"])

    assert args.yontem == "klasik"
    assert args.guven == 0.30
    assert args.model is None
    assert args.kaydet is False


def test_cli_yontem_secenegi():
    args = argumanlari_olustur().parse_args(
        ["yol.jpg", "--yontem", "yolo", "--guven", "0.4"]
    )

    assert args.yontem == "yolo"
    assert args.guven == 0.4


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
