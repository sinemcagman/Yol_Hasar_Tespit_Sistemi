"""Yol hasar tespit sistemi komut satırı arayüzü."""

from __future__ import annotations

import argparse

from yolhasar.classical.pipeline import dosyadan_tespit


def argumanlari_olustur() -> argparse.ArgumentParser:
    """Komut satırı argümanlarını tanımlar."""

    parser = argparse.ArgumentParser(
        description="Klasik görüntü işleme ile yol hasarı tespiti."
    )

    parser.add_argument(
        "girdi",
        help="İşlenecek yol görüntüsünün dosya yolu.",
    )

    parser.add_argument(
        "--goruntu-cikti",
        default="ciktilar/sonuc.png",
        help="İşaretlenmiş görüntünün kaydedileceği yol.",
    )

    parser.add_argument(
        "--rapor-cikti",
        default="ciktilar/rapor.json",
        help="JSON raporunun kaydedileceği yol.",
    )

    parser.add_argument(
        "--min-alan",
        type=float,
        default=20.0,
        help="Tespit edilecek minimum kontur alanı.",
    )

    return parser

def main() -> None:
    """Komut satırı uygulamasını çalıştırır."""

    parser = argumanlari_olustur()
    args = parser.parse_args()

    try:
        rapor = dosyadan_tespit(
            girdi_yolu=args.girdi,
            goruntu_cikti_yolu=args.goruntu_cikti,
            rapor_cikti_yolu=args.rapor_cikti,
            min_alan=args.min_alan,
        )
    except (ValueError, OSError) as hata:
        parser.error(str(hata))

    print(f"Tespit tamamlandı: {len(rapor.tespitler)} olası hasar.")
    print(f"İşaretlenmiş görüntü: {args.goruntu_cikti}")
    print(f"JSON raporu: {args.rapor_cikti}")


if __name__ == "__main__":
    main()