"""RDD2022 (Pascal VOC XML) -> YOLO formatı + train/val ayrımı + data.yaml.

VOC kutusu :  xmin ymin xmax ymax   (piksel)
YOLO satırı:  sinif_no x_merkez y_merkez genislik yukseklik   (0-1 arası, görüntüye oranlı)

Kullanım:
    python veri_hazirla.py                 # görüntüleri TAŞIR (disk dostu)
    python veri_hazirla.py --kopyala       # ham klasör bozulmasın istiyorsan
"""
import argparse
import json
import logging
import random
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from ayarlar import (
    DATA_YAML,
    DOGRULAMA_ORANI,
    HAM_KLASOR,
    RASTGELE_TOHUM,
    SINIF_ADLARI,
    SINIFLAR,
    YOLO_KLASORU,
)

ARKA_PLAN_ORANI = 0.15   # hasarsız görüntüler: hasarlıların en fazla %15'i kadar

log = logging.getLogger("veri_hazirla")


class EtiketHatasi(Exception):
    """Bozuk/eksik XML dosyası için."""


def goruntu_boyutu(goruntu_yolu: Path) -> tuple[int, int]:
    """XML'de <size> yoksa görüntüyü açıp boyutunu okur."""
    from PIL import Image  # sadece gerekirse yüklensin
    with Image.open(goruntu_yolu) as img:
        return img.size            # (genişlik, yükseklik)


def voc_oku(xml_yolu: Path, goruntu_yolu: Path) -> list[str]:
    """Bir XML dosyasını YOLO satırlarına çevirir. Bizim 4 sınıf dışındakiler atlanır."""
    try:
        kok = ET.parse(xml_yolu).getroot()
    except ET.ParseError as hata:
        raise EtiketHatasi(f"{xml_yolu.name}: {hata}") from hata

    boyut = kok.find("size")
    gen = int(float(boyut.findtext("width", "0"))) if boyut is not None else 0
    yuk = int(float(boyut.findtext("height", "0"))) if boyut is not None else 0
    if gen <= 0 or yuk <= 0:
        gen, yuk = goruntu_boyutu(goruntu_yolu)

    satirlar = []
    for nesne in kok.iter("object"):
        ad = (nesne.findtext("name") or "").strip()
        if ad not in SINIFLAR:
            continue
        kutu = nesne.find("bndbox")
        if kutu is None:
            continue
        x1, y1, x2, y2 = (float(kutu.findtext(k, "0")) for k in ("xmin", "ymin", "xmax", "ymax"))
        # Görüntü dışına taşan kutuları kırp
        x1, x2 = max(0.0, min(x1, x2)), min(float(gen), max(x1, x2))
        y1, y2 = max(0.0, min(y1, y2)), min(float(yuk), max(y1, y2))
        if x2 - x1 < 2 or y2 - y1 < 2:          # anlamsız küçük kutu
            continue
        xm, ym = (x1 + x2) / 2 / gen, (y1 + y2) / 2 / yuk
        w, h = (x2 - x1) / gen, (y2 - y1) / yuk
        satirlar.append(f"{SINIFLAR.index(ad)} {xm:.6f} {ym:.6f} {w:.6f} {h:.6f}")
    return satirlar


def ulke_ornekleri(ulke_klasoru: Path) -> list[tuple[Path, list[str]]]:
    """Bir ülkedeki (görüntü, yolo_satırları) çiftlerini döner."""
    goruntuler = ulke_klasoru / "train" / "images"
    xmller = ulke_klasoru / "train" / "annotations" / "xmls"
    ornekler, hatali = [], 0
    for goruntu in sorted(goruntuler.glob("*.jpg")):
        xml = xmller / f"{goruntu.stem}.xml"
        try:
            satirlar = voc_oku(xml, goruntu) if xml.exists() else []
        except EtiketHatasi as hata:
            log.warning("Atlandı: %s", hata)
            hatali += 1
            continue
        ornekler.append((goruntu, satirlar))
    if hatali:
        log.warning("%s: %d bozuk etiket atlandı", ulke_klasoru.name, hatali)
    return ornekler


def bol(ornekler: list, oran: float, tohum: int) -> tuple[list, list]:
    """Karıştırıp train/val diye ikiye böler."""
    karisik = ornekler[:]
    random.Random(tohum).shuffle(karisik)
    n_val = round(len(karisik) * oran)
    return karisik[n_val:], karisik[:n_val]


def yaz(ornekler: list, bolum: str, hedef: Path, kopyala: bool) -> None:
    img_dir = hedef / "images" / bolum
    lbl_dir = hedef / "labels" / bolum
    img_dir.mkdir(parents=True, exist_ok=True)
    lbl_dir.mkdir(parents=True, exist_ok=True)
    tasi = shutil.copy2 if kopyala else shutil.move
    for goruntu, satirlar in ornekler:
        tasi(str(goruntu), img_dir / goruntu.name)
        # Boş .txt = "bu görüntüde hasar yok" (arka plan örneği)
        (lbl_dir / f"{goruntu.stem}.txt").write_text("\n".join(satirlar), encoding="utf-8")


def data_yaml_yaz(hedef: Path) -> Path:
    # Ultralytics'in istediği YAML'i elle yazıyoruz (ek kütüphane gerekmez).
    isimler = "\n".join(f"  {i}: {s}" for i, s in enumerate(SINIFLAR))
    yaml_yolu = hedef / DATA_YAML.name
    yaml_yolu.write_text(
        f"# RDD2022 -> YOLO  (sınıflar: {', '.join(f'{s}={SINIF_ADLARI[s]}' for s in SINIFLAR)})\n"
        f"path: {hedef.as_posix()}\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"names:\n{isimler}\n",
        encoding="utf-8",
    )
    return yaml_yolu


def istatistik(ornekler: list) -> dict:
    sayac = {s: 0 for s in SINIFLAR}
    for _, satirlar in ornekler:
        for satir in satirlar:
            sayac[SINIFLAR[int(satir.split()[0])]] += 1
    return {"goruntu": len(ornekler),
            "hasarsiz_goruntu": sum(1 for _, s in ornekler if not s),
            "kutu": sayac}


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="RDD2022'yi YOLO formatına çevir")
    ayristirici.add_argument("--ham", type=Path, default=HAM_KLASOR)
    ayristirici.add_argument("--hedef", type=Path, default=YOLO_KLASORU)
    ayristirici.add_argument("--val-orani", type=float, default=DOGRULAMA_ORANI)
    ayristirici.add_argument("--ulkeler", nargs="+", default=None, help="sadece bu ülkeler")
    ayristirici.add_argument("--kopyala", action="store_true", help="taşıma yerine kopyala")
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")

    ulkeler = sorted(p for p in args.ham.iterdir() if (p / "train" / "images").is_dir()
                     and (args.ulkeler is None or p.name in args.ulkeler))
    if not ulkeler:
        raise SystemExit(f"{args.ham} içinde ülke klasörü yok. Önce: python veri_indir.py")

    rapor, tum_train, tum_val = {}, [], []
    for ulke in ulkeler:
        ornekler = ulke_ornekleri(ulke)
        hasarli = [o for o in ornekler if o[1]]
        hasarsiz = [o for o in ornekler if not o[1]]
        random.Random(RASTGELE_TOHUM).shuffle(hasarsiz)
        hasarsiz = hasarsiz[: int(len(hasarli) * ARKA_PLAN_ORANI)]
        # Her ülke kendi içinde bölünür -> val'de her ülkeden temsil olur
        train, val = bol(hasarli + hasarsiz, args.val_orani, RASTGELE_TOHUM)
        tum_train += train
        tum_val += val
        rapor[ulke.name] = {"train": istatistik(train), "val": istatistik(val)}
        log.info("%-14s train=%5d  val=%4d", ulke.name, len(train), len(val))

    yaz(tum_train, "train", args.hedef, args.kopyala)
    yaz(tum_val, "val", args.hedef, args.kopyala)
    yaml_yolu = data_yaml_yaz(args.hedef)
    rapor["TOPLAM"] = {"train": istatistik(tum_train), "val": istatistik(tum_val)}
    (args.hedef / "istatistik.json").write_text(
        json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Bitti -> %s", yaml_yolu)
    print(json.dumps(rapor["TOPLAM"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
