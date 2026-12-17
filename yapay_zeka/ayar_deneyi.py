"""Çıkarım ayarlarını (görüntü boyutu, TTA, güven eşiği) birden çok etiketli sette karşılaştırır.

Model yeniden eğitilmeden, eğitimde görülmemiş ülkelerdeki başarıyı artıran ayarı
bulmak için kullanıldı. Her set için precision / recall / F1 (IoU ≥ 0.5) ve süre yazar.

Kullanım:
    python ayar_deneyi.py veri/val_ornek veri/norvec veri/cin
"""
import argparse
import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ayarlar import PROJE_KLASORU  # noqa: E402

from yolhasar.ml import YoloTespitci  # noqa: E402
from yolhasar.ml.karsilastirma import YontemSonucu, ornekleri_bul, rapordan, sonuca_ekle  # noqa: E402
from yolhasar.preprocessing import yukle  # noqa: E402

AYARLAR = {
    "eski: 640, eşik 0.25": {"imgsz": 640, "tta": False, "guven_esigi": 0.25},
    "640 + TTA": {"imgsz": 640, "tta": True, "guven_esigi": 0.25},
    "uyarlamalı boyut": {"imgsz": "oto", "tta": False, "guven_esigi": 0.25},
    "uyarlamalı + TTA, eşik 0.25": {"imgsz": "oto", "tta": True, "guven_esigi": 0.25},
    "uyarlamalı + TTA, eşik 0.30 (varsayılan)": {"imgsz": "oto", "tta": True, "guven_esigi": 0.30},
    "1280 + TTA": {"imgsz": 1280, "tta": True, "guven_esigi": 0.25},
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("setler", nargs="+", type=Path,
                    help="jpg+xml ya da veri/yolo düzeninde klasörler")
    ap.add_argument("--cikti", type=Path,
                    default=PROJE_KLASORU / "degerlendirme" / "ayar_deneyi.json")
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)

    veri = {}
    for klasor in a.setler:
        ornekler = []
        for yol, oku in ornekleri_bul(klasor):
            img = yukle(yol)
            ornekler.append((img, oku(img.shape[1], img.shape[0])))
        veri[klasor.as_posix()] = ornekler

    ilk = YoloTespitci()
    ilk.tespit(next(iter(veri.values()))[0][0])  # ısınma (CUDA başlatma süreye katılmasın)
    model = ilk._model

    sonuclar = {}
    for ad, ayar in AYARLAR.items():
        tespitci = YoloTespitci(model=model, **ayar)
        satir = {}
        for set_adi, ornekler in veri.items():
            s = YontemSonucu(ad)
            for img, gercek in ornekler:
                bas = time.perf_counter()
                rapor = tespitci.tespit(img)
                sonuca_ekle(s, rapordan(rapor), gercek, (time.perf_counter() - bas) * 1000)
            satir[set_adi] = {**s.genel.sozluk(), "goruntu": len(ornekler),
                              "ms": round(s.ortalama_ms, 1)}
        sonuclar[ad] = satir
        print(f"{ad:42s}", "  ".join(f"{k}: F1 {v['f1']:.3f} ({v['ms']:.0f} ms)"
                                     for k, v in satir.items()), flush=True)

    a.cikti.parent.mkdir(parents=True, exist_ok=True)
    a.cikti.write_text(json.dumps(sonuclar, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSonuç -> {a.cikti}")


if __name__ == "__main__":
    main()
