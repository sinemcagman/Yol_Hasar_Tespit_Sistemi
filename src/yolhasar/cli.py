"""Yol hasar tespit sistemi komut satırı arayüzü."""

from __future__ import annotations

import argparse
import sqlite3

from yolhasar.hat import dosyadan_tespit
from yolhasar.storage.database import (
    baglanti_olustur,
    rapor_kaydet,
    tablolari_olustur,
)


def argumanlari_olustur() -> argparse.ArgumentParser:
    """Komut satırı argümanlarını tanımlar."""

    parser = argparse.ArgumentParser(
        description="Yol hasarı tespit sistemi."
    )

    parser.add_argument("girdi", help="İşlenecek görüntünün dosya yolu.")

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
        "--yontem",
        choices=["klasik", "yolo"],
        default="klasik",
        help="Tespit yöntemi.",
    )

    parser.add_argument(
        "--model",
        default=None,
        help="YOLO model dosyasının yolu.",
    )

    parser.add_argument(
        "--guven",
        type=float,
        default=0.30,
        help="YOLO için en düşük güven skoru (0-1).",
    )

    parser.add_argument(
        "--tta-yok",
        action="store_true",
        help="YOLO'da test anı artırmayı kapat (daha hızlı; görülmemiş yollarda daha az hassas).",
    )

    parser.add_argument(
        "--min-alan",
        type=float,
        default=20.0,
        help="Klasik yöntemde minimum kontur alanı.",
    )

    parser.add_argument(
        "--kaydet",
        action="store_true",
        help="Raporu SQLite veritabanına kaydet.",
    )

    return parser


def main() -> None:
    """Komut satırı uygulamasını çalıştırır."""

    parser = argumanlari_olustur()
    args = parser.parse_args()

    try:
        rapor = dosyadan_tespit(
            girdi=args.girdi,
            yontem=args.yontem,
            goruntu_cikti=args.goruntu_cikti,
            rapor_cikti=args.rapor_cikti,
            model_yolu=args.model,
            guven_esigi=args.guven,
            min_alan=args.min_alan,
        )

        if args.kaydet:
            baglanti = baglanti_olustur()
            try:
                tablolari_olustur(baglanti)
                rapor_id = rapor_kaydet(baglanti, rapor)
            finally:
                baglanti.close()

            print(f"Veritabanı kayıt numarası: {rapor_id}")

    except (ValueError, OSError, RuntimeError, sqlite3.Error) as hata:
        parser.error(str(hata))

    print(f"\nTespit tamamlandı: {len(rapor.tespitler)} olası hasar.")
    print(f"Yöntem: {rapor.yontem}")

    if rapor.model:
        print(f"Model: {rapor.model}")

    print(f"En yüksek şiddet: {rapor.en_yuksek_siddet()}")
    print(f"Hasar türlerine göre sayılar: {rapor.tur_sayilari()}")
    print(f"İşaretlenmiş görüntü: {args.goruntu_cikti}")
    print(f"JSON raporu: {args.rapor_cikti}")


if __name__ == "__main__":
    main()
