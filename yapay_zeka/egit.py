"""YOLOv8'i RDD2022 üzerinde eğitir.

Kullanım:
    python egit.py --deneme                      # 1 epoch, küçük parça: hat çalışıyor mu?
    python egit.py                               # yolov8s, 60 epoch
    python egit.py --model yolov8n.pt --epoch 100 --batch 16
    python egit.py --devam calismalar/yolov8s_rdd/weights/last.pt

Windows notu: DataLoader alt süreç açtığı için kod MUTLAKA
`if __name__ == "__main__":` içinde çalışmalı (4. hafta konusu!).
"""
import argparse
import logging
import shutil
from pathlib import Path

from ayarlar import (
    CALISMA_KLASORU,
    DATA_YAML,
    PROJE_KLASORU,
    VARSAYILAN_BATCH,
    VARSAYILAN_EPOCH,
    VARSAYILAN_IMGSZ,
    VARSAYILAN_MODEL,
)
from uyanik_tut import Uyanik, uykuyu_engelle

MODEL_KLASORU = PROJE_KLASORU / "modeller"
log = logging.getLogger("egit")


class VeriSetiYokHatasi(Exception):
    pass


def pin_memory_kapat() -> None:
    """Windows + laptop GPU'da DataLoader'ın pin_memory adımı
    'CUDA error: resource already mapped' verip eğitimi düşürüyor. Ultralytics bunu
    ayar olarak sunmadığı için build_dataloader'ı sarıp pin_memory=False yapıyoruz."""
    from ultralytics.data import build
    from ultralytics.models.yolo.detect import train as det_train
    from ultralytics.models.yolo.detect import val as det_val

    asil = build.build_dataloader

    def pinsiz(*args, **kwargs):
        kwargs["pin_memory"] = False
        return asil(*args, **kwargs)

    det_train.build_dataloader = pinsiz
    det_val.build_dataloader = pinsiz


def eski_yedekleri_sil(trainer) -> None:
    """Ultralytics geri çağrısı (her kayıttan sonra): epochN.pt yedeklerinden sadece
    AÇILABİLİR en yenisini tutar. Her biri 111 MB; disk dolunca kayıt yarım kalıyordu."""
    yedekler = sorted(Path(trainer.wdir).glob("epoch*.pt"), key=lambda p: p.stat().st_mtime)
    saglam = [p for p in yedekler if p.stat().st_size > 0]
    for eski in yedekler:
        if saglam and eski != saglam[-1]:
            eski.unlink(missing_ok=True)


def egit(model_adi: str, epoch: int, batch: int, imgsz: int, ad: str,
         deneme: bool = False, devam: Path | None = None, data: Path = DATA_YAML,
         workers: int = 2) -> Path:
    from ultralytics import YOLO  # ağır kütüphane: sadece gerekince yükle

    pin_memory_kapat()
    if uykuyu_engelle():
        log.info("Eğitim boyunca Windows uykuya geçmeyecek (kapak kapatılmadıkça).")

    if not data.exists():
        raise VeriSetiYokHatasi(f"{data} yok. Önce: python veri_hazirla.py")

    if devam is not None:
        log.info("Kaldığı yerden devam: %s", devam)
        model = YOLO(str(devam))
        model.add_callback("on_model_save", eski_yedekleri_sil)
        sonuc = model.train(resume=True)
    else:
        model = YOLO(model_adi)           # COCO'da önceden eğitilmiş ağırlıklar (transfer öğrenme)
        model.add_callback("on_model_save", eski_yedekleri_sil)
        sonuc = model.train(
            data=str(data),
            epochs=1 if deneme else epoch,
            fraction=0.05 if deneme else 1.0,   # denemede verinin %5'i
            imgsz=imgsz,
            batch=batch,
            workers=workers,      # Windows'ta her worker torch'u baştan yükler (~2-3 GB)
            project=str(CALISMA_KLASORU),
            name=f"{ad}_deneme" if deneme else ad,
            exist_ok=deneme,
            patience=20,          # 20 epoch iyileşme yoksa dur (erken durdurma)
            cos_lr=True,          # öğrenme oranını kosinüs eğrisiyle azalt
            close_mosaic=10,      # son 10 epoch mozaik artırmayı kapat
            fliplr=0.5,           # yatay çevirme: yol sağ-sol simetrik
            flipud=0.0,           # dikey çevirme anlamsız (gökyüzü aşağıda olmaz)
            amp=True,             # yarı hassasiyet: 4 GB VRAM'e sığmak için
            seed=42,
            plots=True,
            save_period=3,        # her 3 epoch'ta ayrı yedek: last.pt bozulursa buradan devam
        )
    en_iyi = Path(sonuc.save_dir) / "weights" / "best.pt"
    if not deneme and en_iyi.exists():
        MODEL_KLASORU.mkdir(exist_ok=True)
        hedef = MODEL_KLASORU / f"{ad}_best.pt"
        shutil.copy2(en_iyi, hedef)
        log.info("En iyi model kopyalandı -> %s", hedef)
        return hedef
    return en_iyi


def guvenli_egit(ad: str, deneme_hakki: int) -> None:
    """Eğitimi ALT SÜREÇTE çalıştırır; çökerse (ör. CUDA OOM) last.pt'den devam ettirir.
    Alt süreç şart: çöken CUDA bağlamı aynı süreçte güvenle temizlenemez."""
    import subprocess
    import sys

    # Kendi argümanlarımızı --yeniden-dene olmadan aynen alt sürece veriyoruz.
    argumanlar, atla = [], False
    for a in sys.argv[1:]:
        if atla:
            atla = False
            continue
        if a == "--yeniden-dene":
            atla = True
            continue
        if not a.startswith("--yeniden-dene="):
            argumanlar.append(a)

    komut = [sys.executable, __file__, *argumanlar]
    with Uyanik() as uyanik:
        log.info("Prizdeyken ekran/uyku kapanması eğitim boyunca kapatıldı (eski: %s sn), "
                 "bitince geri yüklenecek.", uyanik.eski_ayarlar)
        for deneme in range(deneme_hakki + 1):
            log.info("Başlatılıyor (%d. deneme): %s", deneme + 1, " ".join(komut[1:]))
            if subprocess.run(komut).returncode == 0:
                return
            agirliklar = CALISMA_KLASORU / ad / "weights"
            devam = saglam_checkpoint(agirliklar)
            if devam is not None:
                log.warning("Eğitim çöktü; %s'den devam edilecek.", devam.name)
                komut = [sys.executable, __file__, "--devam", str(devam), "--ad", ad]
            elif (agirliklar / "best.pt").exists():
                # Bozuk last.pt (ör. yazarken uyku): en iyi ağırlıkla YENİ bir eğitim başlat.
                log.warning("Devam edilebilir checkpoint yok; best.pt'den yeni eğitim başlıyor.")
                yeni_ad = f"{ad}_devam"
                komut = [sys.executable, __file__, *argumanlar,
                         "--model", str(agirliklar / "best.pt"), "--ad", yeni_ad]
                ad = yeni_ad
            else:
                raise SystemExit("Eğitim ilk epoch bitmeden çöktü, devam edilecek ağırlık yok.")
    raise SystemExit(f"{deneme_hakki} yeniden denemeden sonra da başarısız.")


def saglam_checkpoint(klasor: Path) -> Path | None:
    """last.pt ve epochN.pt içinden AÇILABİLEN en yenisini bulur.
    (Uyku/disk dolması checkpoint'i yazarken gelirse dosya 0 bayt / yarım kalabiliyor.)
    torch.save dosyaları zip biçimindedir; yarım yazılmış dosyanın sondaki zip dizini
    eksik olur. Böylece torch'u yüklemeden (1+ GB sanal bellek) kontrol edebiliyoruz."""
    import zipfile
    adaylar = sorted(klasor.glob("*.pt"), key=lambda p: p.stat().st_mtime, reverse=True)
    for aday in adaylar:
        if aday.name == "best.pt":
            continue                     # best.pt'de optimizer durumu yok, resume edilemez
        if aday.stat().st_size > 0 and zipfile.is_zipfile(aday):
            return aday
        log.warning("%s bozuk/yarım, atlanıyor", aday.name)
    return None


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="YOLOv8 yol hasarı eğitimi")
    ayristirici.add_argument("--model", default=VARSAYILAN_MODEL,
                             help="yolov8n.pt (hızlı) / yolov8s.pt (dengeli) / "
                                  "yolov8m.pt (4 GB'a zor sığar)")
    ayristirici.add_argument("--epoch", type=int, default=VARSAYILAN_EPOCH)
    ayristirici.add_argument("--batch", type=int, default=VARSAYILAN_BATCH)
    ayristirici.add_argument("--imgsz", type=int, default=VARSAYILAN_IMGSZ)
    ayristirici.add_argument("--ad", default=None, help="çıktı klasörü adı")
    ayristirici.add_argument("--deneme", action="store_true", help="1 epoch hızlı kontrol")
    ayristirici.add_argument("--workers", type=int, default=2,
                             help="veri yükleyici süreç sayısı (RAM yetmezse 0-1)")
    ayristirici.add_argument("--data", type=Path, default=DATA_YAML, help="data.yaml yolu")
    ayristirici.add_argument("--devam", type=Path, default=None, help="last.pt yolu")
    ayristirici.add_argument("--yeniden-dene", type=int, default=0, metavar="N",
                             help="çökerse last.pt'den en fazla N kez devam et (gece eğitimi için)")
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")
    ad = args.ad or f"{Path(args.model).stem}_rdd"
    if args.yeniden_dene > 0:
        guvenli_egit(ad, args.yeniden_dene)
        return
    try:
        yol = egit(args.model, args.epoch, args.batch, args.imgsz, ad, args.deneme, args.devam,
                   args.data, args.workers)
        print(f"\nModel: {yol}")
    except VeriSetiYokHatasi as hata:
        log.error(hata)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
