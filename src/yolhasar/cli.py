"""Yol hasar tespit sistemi komut satırı arayüzü."""

from __future__ import annotations

import argparse

from yolhasar.classical.pipeline import dosyadan_tespit


def argumanlari_olustur() -> argparse.ArgumentParser:
    """Komut satırı argümanlarını tanımlar."""

    parser = argparse.ArgumentParser(
        description="Yol hasarı tespiti (klasik görüntü işleme veya YOLOv8)."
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
        "--yontem",
        choices=["klasik", "yolo"],
        default="klasik",
        help="Tespit yöntemi: kural tabanlı klasik görüntü işleme veya eğitilmiş YOLOv8 modeli.",
    )

    parser.add_argument(
        "--model",
        default=None,
        help="YOLO model dosyası (varsayılan: yapay_zeka/modeller içindeki eğitilmiş model).",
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
        help="Klasik yöntemde tespit edilecek minimum kontur alanı.",
    )

    return parser

def _yolo_ile(args: argparse.Namespace):
    from yolhasar.ml import YoloTespitci, yolo_kullanilabilir
    from yolhasar.ml.cizim import dosyadan_yolo_tespit

    if args.model is None and not yolo_kullanilabilir():
        raise ImportError(
            "YOLO kullanılamıyor: 'pip install ultralytics' ile kurun ve "
            "yapay_zeka/modeller/ içinde model olduğundan emin olun."
        )
    tespitci = YoloTespitci(args.model, guven_esigi=args.guven, tta=not args.tta_yok)
    return dosyadan_yolo_tespit(args.girdi, args.goruntu_cikti, args.rapor_cikti, tespitci)


def main() -> None:
    """Komut satırı uygulamasını çalıştırır."""

    parser = argumanlari_olustur()
    args = parser.parse_args()

    try:
        if args.yontem == "yolo":
            rapor = _yolo_ile(args)
        else:
            rapor = dosyadan_tespit(
                girdi_yolu=args.girdi,
                goruntu_cikti_yolu=args.goruntu_cikti,
                rapor_cikti_yolu=args.rapor_cikti,
                min_alan=args.min_alan,
            )
    except (ValueError, OSError, ImportError) as hata:
        parser.error(str(hata))

    print(f"Tespit tamamlandı: {len(rapor.tespitler)} olası hasar.")
    print(f"İşaretlenmiş görüntü: {args.goruntu_cikti}")
    print(f"JSON raporu: {args.rapor_cikti}")


if __name__ == "__main__":
    main()
