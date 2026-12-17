"""(İsteğe bağlı) Roboflow Universe'ten ek veri indirip bizim YOLO setine ekler.

Roboflow indirmek için ücretsiz hesap + API anahtarı ister:
  1) https://app.roboflow.com -> Settings -> API Keys -> "Private API Key" kopyala
  2) PowerShell:  $env:ROBOFLOW_API_KEY = "anahtar"
  3) python roboflow_ekle.py --calisma-alani rdd2022 --proje road-damage-iztzn --surum 1

Farklı projelerde sınıf adları farklıdır ("pothole", "Pothole", "crack"...). SINIF_ESLEME
sözlüğü bunları bizim D00/D10/D20/D40'a çevirir; eşlenemeyen sınıflar ATILIR.
Örnek projeler (sayfalarından sürüm numarasına bakın):
  https://universe.roboflow.com/rdd2022/road-damage-iztzn
  https://universe.roboflow.com/yolov8roaddamage/rdd2022-lmhhm
"""
import argparse
import logging
import os
import shutil
from pathlib import Path

from ayarlar import SINIFLAR, VERI_KLASORU, YOLO_KLASORU

SINIF_ESLEME = {
    "d00": "D00", "longitudinal crack": "D00", "longitudinal_crack": "D00",
    "d10": "D10", "transverse crack": "D10", "transverse_crack": "D10",
    "d20": "D20", "alligator crack": "D20", "alligator_crack": "D20",
    "d40": "D40", "pothole": "D40", "potholes": "D40",
}
log = logging.getLogger("roboflow_ekle")


def yaml_isimleri(data_yaml: Path) -> list[str]:
    """Roboflow'un data.yaml'ındaki names: [...] listesini (ek kütüphanesiz) okur."""
    for satir in data_yaml.read_text(encoding="utf-8").splitlines():
        if satir.startswith("names:"):
            icerik = satir.split(":", 1)[1].strip().strip("[]")
            return [p.strip().strip("'\"") for p in icerik.split(",") if p.strip()]
    raise ValueError(f"{data_yaml} içinde 'names:' bulunamadı")


def ekle(indirilen: Path, onek: str) -> dict[str, int]:
    isimler = yaml_isimleri(indirilen / "data.yaml")
    eslesme = {i: SINIF_ESLEME.get(ad.lower()) for i, ad in enumerate(isimler)}
    log.info("Sınıf eşlemesi: %s", {isimler[i]: v for i, v in eslesme.items()})
    sayac = {"train": 0, "val": 0}
    for rf_bolum, bizim_bolum in [("train", "train"), ("valid", "val"), ("test", "val")]:
        etiketler = indirilen / rf_bolum / "labels"
        if not etiketler.is_dir():
            continue
        for txt in etiketler.glob("*.txt"):
            yeni = []
            for satir in txt.read_text(encoding="utf-8").splitlines():
                parca = satir.split()
                if len(parca) != 5:          # poligon (segmentasyon) satırı -> atla
                    continue
                hedef_sinif = eslesme.get(int(parca[0]))
                if hedef_sinif:
                    yeni.append(" ".join([str(SINIFLAR.index(hedef_sinif))] + parca[1:]))
            if not yeni:
                continue
            adaylar = (indirilen / rf_bolum / "images").glob(f"{txt.stem}.*")
            goruntu = next(adaylar, None)
            if goruntu is None:
                continue
            ad = f"{onek}_{txt.stem}"
            shutil.copy2(goruntu, YOLO_KLASORU / "images" / bizim_bolum / f"{ad}{goruntu.suffix}")
            (YOLO_KLASORU / "labels" / bizim_bolum / f"{ad}.txt").write_text(
                "\n".join(yeni), encoding="utf-8")
            sayac[bizim_bolum] += 1
    return sayac


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="Roboflow verisini setimize ekle")
    ayristirici.add_argument("--calisma-alani", required=True)
    ayristirici.add_argument("--proje", required=True)
    ayristirici.add_argument("--surum", type=int, required=True)
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    anahtar = os.environ.get("ROBOFLOW_API_KEY")
    if not anahtar:
        raise SystemExit(
            "ROBOFLOW_API_KEY ortam değişkeni yok (dosyanın başındaki açıklamaya bakın).")
    if not (YOLO_KLASORU / "images" / "train").is_dir():
        raise SystemExit("Önce ana seti hazırlayın: python veri_hazirla.py")

    from roboflow import Roboflow  # pip install roboflow
    hedef = VERI_KLASORU / "roboflow" / f"{args.proje}_v{args.surum}"
    proje = Roboflow(api_key=anahtar).workspace(args.calisma_alani).project(args.proje)
    proje.version(args.surum).download("yolov8", location=str(hedef))
    sayac = ekle(hedef, onek=f"rf_{args.proje}")
    log.info("Eklendi: %s", sayac)
    # Ultralytics etiket listesini labels/*.cache'te tutar; yeni dosyaları görsün diye sil.
    for onbellek in (YOLO_KLASORU / "labels").glob("*.cache"):
        onbellek.unlink()


if __name__ == "__main__":
    main()
