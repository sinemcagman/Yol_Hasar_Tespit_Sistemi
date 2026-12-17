"""Eğitilmiş modeli doğrulama setinde ölçer, rapor için metrik ve örnek görüntü üretir.

    python degerlendir.py                          # modeller/ içindeki en yeni model
    python degerlendir.py --model modeller/yolov8s_rdd_best.pt --ornek 12

Çıktılar (degerlendirme/ klasörü):
    metrikler.json      -> sınıf bazında precision, recall, mAP50, mAP50-95
    ornekler/*.jpg      -> doğrulama görüntülerinde tahminler (Türkçe etiketli)
    karsilastirma.jpg   -> solda gerçek etiket, sağda model tahmini (ilk 4 örnek)
"""
import argparse
import json
import logging
import random
from pathlib import Path

import cv2
import goruntu_isleme as gi
import numpy as np
from ayarlar import DATA_YAML, PROJE_KLASORU, SINIF_ADLARI, SINIFLAR, YOLO_KLASORU
from tespit import HasarTespitci, varsayilan_model

CIKTI = PROJE_KLASORU / "degerlendirme"
log = logging.getLogger("degerlendir")


def olc(model_yolu: Path, batch: int) -> dict:
    from egit import pin_memory_kapat
    from ultralytics import YOLO
    pin_memory_kapat()
    m = YOLO(str(model_yolu)).val(data=str(DATA_YAML), batch=batch, workers=2,
                                  project=str(CIKTI), name="val", exist_ok=True, plots=True)
    p, r, ap50, ap = m.box.p, m.box.r, m.box.ap50, m.box.ap
    sinif_bazinda = {
        s: {"ad": SINIF_ADLARI[s], "precision": round(float(p[i]), 3),
            "recall": round(float(r[i]), 3), "mAP50": round(float(ap50[i]), 3),
            "mAP50_95": round(float(ap[i]), 3)}
        for i, s in enumerate(SINIFLAR)
    }
    return {"model": model_yolu.name,
            "genel": {"precision": round(float(m.box.mp), 3),
                      "recall": round(float(m.box.mr), 3),
                      "mAP50": round(float(m.box.map50), 3),
                      "mAP50_95": round(float(m.box.map), 3)},
            "sinif_bazinda": sinif_bazinda,
            "hiz_ms": {k: round(v, 1) for k, v in m.speed.items()}}


def gercek_etiketler(goruntu: Path, gen: int, yuk: int) -> list[dict]:
    txt = YOLO_KLASORU / "labels" / "val" / f"{goruntu.stem}.txt"
    kutular = []
    for satir in txt.read_text(encoding="utf-8").splitlines():
        k, xm, ym, w, h = satir.split()
        xm, ym, w, h = float(xm) * gen, float(ym) * yuk, float(w) * gen, float(h) * yuk
        kutular.append({"sinif": SINIFLAR[int(k)], "guven": 1.0,
                        "kutu": [xm - w / 2, ym - h / 2, xm + w / 2, ym + h / 2]})
    return kutular


def ornekler(model_yolu: Path, adet: int) -> None:
    tespitci = HasarTespitci(model_yolu)
    val = sorted((YOLO_KLASORU / "images" / "val").glob("*.jpg"))
    # Her ülkeden eşit örnek seç (dosya adı "Ulke_000123.jpg")
    ulkeler: dict[str, list[Path]] = {}
    for g in val:
        if (YOLO_KLASORU / "labels" / "val" / f"{g.stem}.txt").stat().st_size > 0:
            ulkeler.setdefault(g.stem.rsplit("_", 1)[0], []).append(g)
    rnd = random.Random(7)
    secilen = [g for liste in ulkeler.values() for g in rnd.sample(liste, adet // len(ulkeler))]

    (CIKTI / "ornekler").mkdir(parents=True, exist_ok=True)
    yan_yana = []
    for g in secilen:
        img = gi.goruntu_oku(g)
        sonuc = tespitci.tespit_et(img)
        cizili = tespitci.ciz(img, sonuc)
        gi.goruntu_yaz(CIKTI / "ornekler" / g.name, cizili)
        if len(yan_yana) < 4:
            gercek = gi.kutulari_ciz(img, gercek_etiketler(g, img.shape[1], img.shape[0]))
            satir = np.hstack([cv2.resize(gercek, (480, 480)), cv2.resize(cizili, (480, 480))])
            yan_yana.append(satir)
        print(f"{g.name:28s} {len(sonuc['tespitler']):2d} tespit  "
              f"puan={sonuc['hasar']['puan']:5.1f} {sonuc['hasar']['seviye']}")
    if yan_yana:
        gi.goruntu_yaz(CIKTI / "karsilastirma.jpg", np.vstack(yan_yana))


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="Modeli değerlendir")
    ayristirici.add_argument("--model", type=Path, default=None)
    ayristirici.add_argument("--ornek", type=int, default=12, help="kaç örnek görüntü çizilsin")
    ayristirici.add_argument("--batch", type=int, default=8)
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    model_yolu = args.model or varsayilan_model()

    CIKTI.mkdir(exist_ok=True)
    metrik = olc(model_yolu, args.batch)
    (CIKTI / "metrikler.json").write_text(json.dumps(metrik, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    print(json.dumps(metrik, ensure_ascii=False, indent=2))
    ornekler(model_yolu, args.ornek)
    log.info("Çıktılar -> %s", CIKTI)


if __name__ == "__main__":
    main()
