"""Videodan kare örnekleme.

Araç kamerası (dashcam) veya telefonla çekilen yol videoları saniyede 25-60 kare
içerir; ardışık kareler neredeyse aynıdır. Her kareyi modele vermek hem yavaştır hem
de aynı hasarı onlarca kez raporlar. Bu modül videodan belirli zaman aralığıyla kare
seçer.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

VIDEO_UZANTILARI = {".mp4", ".avi", ".mov", ".mkv", ".m4v", ".webm"}
VARSAYILAN_FPS = 30.0  # bazı kapsayıcılar FPS bilgisi taşımaz
VARSAYILAN_BULANIK_ESIGI = 40.0


def video_mu(yol: str | Path) -> bool:
    """Dosya uzantısına göre video olup olmadığını söyler."""
    return Path(yol).suffix.lower() in VIDEO_UZANTILARI


@dataclass(frozen=True)
class VideoBilgisi:
    fps: float
    kare_sayisi: int
    genislik: int
    yukseklik: int

    @property
    def sure_sn(self) -> float:
        return self.kare_sayisi / self.fps if self.fps > 0 else 0.0


def netlik(kare: np.ndarray) -> float:
    """Laplace operatörü yanıtının varyansı: kenar ne kadar keskinse o kadar büyük.

    Araç hareket halindeyken kareler sık sık bulanık çıkar; bulanık karede ince
    çatlaklar kaybolur. Sonucun çözünürlükten bağımsız olması için ölçüm uzun kenarı
    640 piksele küçültülmüş gri görüntüde yapılır.
    """
    gri = kare if kare.ndim == 2 else cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY)
    uzun = max(gri.shape[:2])
    if uzun > 640:
        olcek = 640 / uzun
        gri = cv2.resize(gri, None, fx=olcek, fy=olcek, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(gri, cv2.CV_64F).var())


def bulanik_mi(kare: np.ndarray, esik: float = VARSAYILAN_BULANIK_ESIGI) -> bool:
    return netlik(kare) < esik


def _ac(yol: str | Path) -> cv2.VideoCapture:
    if not Path(yol).is_file():
        raise ValueError(f"video bulunamadı: {yol}")
    cap = cv2.VideoCapture(str(yol))
    if not cap.isOpened():
        raise ValueError(f"video açılamadı: {yol}")
    return cap


def video_bilgisi(yol: str | Path) -> VideoBilgisi:
    cap = _ac(yol)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or VARSAYILAN_FPS
        return VideoBilgisi(
            fps=fps,
            kare_sayisi=int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            genislik=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            yukseklik=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        )
    finally:
        cap.release()


def kare_ornekle(
    yol: str | Path,
    aralik_sn: float = 1.0,
    azami_kare: int | None = None,
    bulanik_esigi: float | None = None,
) -> Iterator[tuple[float, np.ndarray]]:
    """Videodan her ``aralik_sn`` saniyede bir kare üretir: ``(zaman_sn, BGR kare)``.

    ``bulanik_esigi`` verilirse sıradaki kare bulanıksa (``netlik < eşik``) aynı zaman
    dilimi içinde ilk net kare aranır; dilimde hiç net kare yoksa o dilim atlanır.

    Kareler sırayla okunur; seçilmeyenler yalnızca ``grab()`` ile atlanır, çözülmez.
    Bu, ``CAP_PROP_POS_FRAMES`` ile atlamaktan hem hızlı hem de (anahtar kare
    olmayan konumlarda yanlış kare veren kodeklerde) güvenilirdir.
    """
    if aralik_sn <= 0:
        raise ValueError("aralik_sn pozitif olmalı")
    cap = _ac(yol)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or VARSAYILAN_FPS
        sonraki = 0.0
        indeks = 0
        uretilen = 0
        while azami_kare is None or uretilen < azami_kare:
            if not cap.grab():
                break
            zaman = indeks / fps
            indeks += 1
            if zaman + 1e-6 < sonraki:
                continue
            # Bulanık kare yüzünden geride kalındıysa bir sonraki dilime geç
            while zaman + 1e-6 >= sonraki + aralik_sn:
                sonraki += aralik_sn
            ok, kare = cap.retrieve()
            if not ok:
                break
            if bulanik_esigi is not None and bulanik_mi(kare, bulanik_esigi):
                continue  # aynı dilimde sonraki kareye bak
            yield round(zaman, 3), kare
            uretilen += 1
            sonraki += aralik_sn
    finally:
        cap.release()


@dataclass
class KareSonucu:
    zaman_sn: float
    rapor: object  # yolhasar.models.Rapor
    kare_yolu: Path | None = None
    isaretli_yolu: Path | None = None


def videodan_tespit(
    yol: str | Path,
    tespitci=None,
    aralik_sn: float = 1.0,
    bulanik_esigi: float | None = VARSAYILAN_BULANIK_ESIGI,
    cikti_klasoru: str | Path | None = None,
    konum=None,
    azami_kare: int | None = None,
    model_yolu: str | Path | None = None,
    guven_esigi: float | None = None,
    tta: bool = True,
) -> list[KareSonucu]:
    """Videodan örneklenen her kareyi YOLOv8 ile işler.

    ``cikti_klasoru`` verilirse hasar bulunan kareler ham (``<ad>_<zaman>s.jpg``) ve
    işaretli (``<ad>_<zaman>s_isaretli.jpg``) olarak kaydedilir; raporun ``goruntu``
    alanı ham kareyi gösterir, böylece veritabanına yazılan rapor panelde açılabilir.

    Video karelerinde EXIF olmadığı için konum ``konum`` parametresiyle verilir (tüm
    karelere aynı konum yazılır).
    """
    from yolhasar.hat import VARSAYILAN_GUVEN, tespitci_olustur, yolo_tespit
    from yolhasar.preprocessing import kaydet

    yol = Path(yol)
    tespitci = tespitci or tespitci_olustur(
        model_yolu, guven_esigi if guven_esigi is not None else VARSAYILAN_GUVEN, tta
    )
    if cikti_klasoru is not None:
        cikti_klasoru = Path(cikti_klasoru)
        cikti_klasoru.mkdir(parents=True, exist_ok=True)

    sonuclar = []
    for zaman, kare in kare_ornekle(yol, aralik_sn, azami_kare, bulanik_esigi):
        ad = f"{yol.stem}_{zaman:07.1f}s"
        rapor, isaretli = yolo_tespit(
            kare, goruntu_adi=f"{yol.name}@{zaman:.1f}s", tespitci=tespitci
        )
        rapor.goruntu = f"{yol}@{zaman:.1f}s"
        rapor.konum = konum
        rapor.puana_gore_sirala()
        sonuc = KareSonucu(zaman, rapor)
        if cikti_klasoru is not None and rapor.tespitler:
            sonuc.kare_yolu = cikti_klasoru / f"{ad}.jpg"
            sonuc.isaretli_yolu = cikti_klasoru / f"{ad}_isaretli.jpg"
            kaydet(kare, sonuc.kare_yolu)
            kaydet(isaretli, sonuc.isaretli_yolu)
            rapor.goruntu = str(sonuc.kare_yolu)
        sonuclar.append(sonuc)
    return sonuclar
