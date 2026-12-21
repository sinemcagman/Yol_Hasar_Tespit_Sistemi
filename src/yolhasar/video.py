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
) -> Iterator[tuple[float, np.ndarray]]:
    """Videodan her ``aralik_sn`` saniyede bir kare üretir: ``(zaman_sn, BGR kare)``.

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
            ok, kare = cap.retrieve()
            if not ok:
                break
            yield round(zaman, 3), kare
            uretilen += 1
            sonraki += aralik_sn
    finally:
        cap.release()
