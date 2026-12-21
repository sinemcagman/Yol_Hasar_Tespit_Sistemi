"""Yol hasar tespit sistemi komut satırı arayüzü."""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from yolhasar.hat import VARSAYILAN_GUVEN, dosyadan_tespit, tespitci_olustur
from yolhasar.models import Konum
from yolhasar.storage.database import (
    baglanti_olustur,
    rapor_kaydet,
    tablolari_olustur,
)
from yolhasar.video import VARSAYILAN_BULANIK_ESIGI, video_bilgisi, video_mu, videodan_tespit


def argumanlari_olustur() -> argparse.ArgumentParser:
    """Komut satırı argümanlarını tanımlar."""

    parser = argparse.ArgumentParser(
        description="Yol hasarı tespit sistemi (YOLOv8)."
    )

    parser.add_argument(
        "girdi", help="İşlenecek görüntü ya da video (.mp4, .avi, .mov, .mkv ...) dosyası."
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
        "--model",
        default=None,
        help="YOLO model dosyasının yolu.",
    )

    parser.add_argument(
        "--guven",
        type=float,
        default=VARSAYILAN_GUVEN,
        help="YOLO için en düşük güven skoru (0-1).",
    )

    parser.add_argument(
        "--tta-yok",
        action="store_true",
        help="YOLO'da test anı artırmayı kapat (daha hızlı; görülmemiş yollarda daha az hassas).",
    )

    parser.add_argument(
        "--kaydet",
        action="store_true",
        help="Raporu SQLite veritabanına kaydet.",
    )

    video = parser.add_argument_group("video seçenekleri")
    video.add_argument(
        "--aralik", type=float, default=1.0, help="Videodan kaç saniyede bir kare alınacağı."
    )
    video.add_argument(
        "--bulanik-esigi",
        type=float,
        default=VARSAYILAN_BULANIK_ESIGI,
        help="Netliği bu değerin altındaki kareler atlanır (0: kapalı).",
    )
    video.add_argument(
        "--kare-klasoru",
        default="ciktilar/kareler",
        help="Hasar bulunan karelerin (ham ve işaretli) kaydedileceği klasör.",
    )
    video.add_argument("--enlem", type=float, help="Video karelerine yazılacak enlem.")
    video.add_argument("--boylam", type=float, help="Video karelerine yazılacak boylam.")

    return parser


def _veritabanina_yaz(raporlar) -> list[int]:
    baglanti = baglanti_olustur()
    try:
        tablolari_olustur(baglanti)
        return [rapor_kaydet(baglanti, r) for r in raporlar]
    finally:
        baglanti.close()


def video_isle(args, parser: argparse.ArgumentParser) -> None:
    """Videodan kare örnekleyip her karede tespit yapar; özet ve JSON yazar."""

    konum = None
    if args.enlem is not None or args.boylam is not None:
        try:
            konum = Konum(args.enlem, args.boylam)
        except (TypeError, ValueError):
            parser.error("--enlem ve --boylam birlikte ve geçerli verilmeli.")

    bilgi = video_bilgisi(args.girdi)
    print(
        f"Video: {bilgi.genislik}x{bilgi.yukseklik}, {bilgi.fps:.1f} FPS, "
        f"{bilgi.sure_sn:.1f} sn -> her {args.aralik:g} sn'de bir kare"
    )
    sonuclar = videodan_tespit(
        args.girdi,
        tespitci=tespitci_olustur(args.model, args.guven, not args.tta_yok),
        aralik_sn=args.aralik,
        bulanik_esigi=args.bulanik_esigi or None,
        cikti_klasoru=args.kare_klasoru,
        konum=konum,
    )
    hasarli = [s for s in sonuclar if s.rapor.tespitler]
    for s in hasarli:
        siddet = s.rapor.en_yuksek_siddet()
        print(
            f"  {s.zaman_sn:7.1f} sn  {len(s.rapor.tespitler)} hasar  "
            f"{s.rapor.tur_sayilari()}  en yüksek: {siddet.value}"
        )

    rapor_cikti = Path(args.rapor_cikti)
    rapor_cikti.parent.mkdir(parents=True, exist_ok=True)
    rapor_cikti.write_text(
        json.dumps(
            {
                "video": str(args.girdi),
                "aralik_sn": args.aralik,
                "islenen_kare": len(sonuclar),
                "hasarli_kare": len(hasarli),
                "kareler": [{"zaman_sn": s.zaman_sn, **s.rapor.sozluk()} for s in hasarli],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    if args.kaydet and hasarli:
        idler = _veritabanina_yaz([s.rapor for s in hasarli])
        print(f"Veritabanına {len(idler)} kare kaydedildi (kayıt no {idler[0]}-{idler[-1]}).")

    print(f"\nİşlenen kare: {len(sonuclar)}, hasar bulunan kare: {len(hasarli)}")
    print(f"Kareler: {args.kare_klasoru}")
    print(f"JSON raporu: {rapor_cikti}")


def main() -> None:
    """Komut satırı uygulamasını çalıştırır."""

    parser = argumanlari_olustur()
    args = parser.parse_args()

    if video_mu(args.girdi):
        try:
            video_isle(args, parser)
        except (ValueError, OSError, RuntimeError, sqlite3.Error) as hata:
            parser.error(str(hata))
        return

    try:
        rapor = dosyadan_tespit(
            girdi=args.girdi,
            goruntu_cikti=args.goruntu_cikti,
            rapor_cikti=args.rapor_cikti,
            model_yolu=args.model,
            guven_esigi=args.guven,
            tta=not args.tta_yok,
        )

        if args.kaydet:
            (rapor_id,) = _veritabanina_yaz([rapor])
            print(f"Veritabanı kayıt numarası: {rapor_id}")

    except (ValueError, OSError, RuntimeError, sqlite3.Error) as hata:
        parser.error(str(hata))

    print(f"\nTespit tamamlandı: {len(rapor.tespitler)} olası hasar.")
    print(f"Yöntem: {rapor.yontem}")

    if rapor.model:
        print(f"Model: {rapor.model}")

    siddet = rapor.en_yuksek_siddet()
    print(f"En yüksek şiddet: {siddet.value if siddet else 'hasar yok'}")
    print(f"Hasar türlerine göre sayılar: {rapor.tur_sayilari()}")
    print(f"İşaretlenmiş görüntü: {args.goruntu_cikti}")
    print(f"JSON raporu: {args.rapor_cikti}")


if __name__ == "__main__":
    main()
