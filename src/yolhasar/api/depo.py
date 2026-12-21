"""API'nin veri katmanı: ``yolhasar.storage`` üzerine panelin ihtiyaç duyduğu sorgular.

Yanıt biçimleri ``web/API_SOZLESMESI.md`` ile birebir aynıdır (``RaporOzet``,
``RaporDetay``). Özgün dosya adı backend tablosunda olmadığı için ``panel_ek``
yardımcı tablosunda tutulur; CLI'nin ``--kaydet`` ile yazdığı raporlarda bu kayıt
yoktur, o zaman dosya yolunun adı gösterilir.
"""

from __future__ import annotations

import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

from yolhasar.models import Rapor
from yolhasar.storage import database as db

_SIDDET_SIRASI = ["dusuk", "orta", "yuksek", "kritik"]


def yerel_saat(tarih: str) -> str:
    """SQLite ``CURRENT_TIMESTAMP`` UTC yazar; sözleşme saat dilimsiz yerel saat ister."""
    utc = datetime.fromisoformat(tarih).replace(tzinfo=timezone.utc)
    return utc.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")


def guvenli_ad(ad: str) -> str:
    """Yüklenen dosyanın adını klasör bileşenlerinden ve özel karakterlerden arındırır."""
    ad = Path(ad.replace("\\", "/")).name
    return re.sub(r"[^\w.\-]+", "_", ad)[:120] or "goruntu"


def _en_yuksek_siddet(tespitler: list[dict]) -> str | None:
    if not tespitler:
        return None
    return max((t["siddet"] for t in tespitler), key=_SIDDET_SIRASI.index)


def rapor_json(kayit: dict, dosya_adi: str | None, detay: bool) -> dict:
    """``database.rapor_getir`` çıktısını sözleşmedeki ``RaporOzet``/``RaporDetay`` yapar."""
    r = kayit["rapor"]
    tespitler = sorted(kayit["tespitler"], key=lambda t: t["puan"], reverse=True)
    tur_sayilari: dict[str, int] = {}
    for t in tespitler:
        tur_sayilari[t["tur"]] = tur_sayilari.get(t["tur"], 0) + 1
    konum = (
        {"enlem": r["enlem"], "boylam": r["boylam"]}
        if r["enlem"] is not None and r["boylam"] is not None
        else None
    )
    sonuc = {
        "id": r["id"],
        "dosya_adi": dosya_adi or Path(r["goruntu"]).name,
        "goruntu_url": f"/api/raporlar/{r['id']}/goruntu",
        "genislik": r["genislik"],
        "yukseklik": r["yukseklik"],
        "konum": konum,
        "olusturma_tarihi": yerel_saat(r["olusturma_tarihi"]),
        "yontem": r.get("yontem") or "yolo",
        "model": r.get("model"),
        "tespit_sayisi": len(tespitler),
        "tur_sayilari": tur_sayilari,
        "en_yuksek_siddet": _en_yuksek_siddet(tespitler),
        "en_yuksek_puan": round(tespitler[0]["puan"], 2) if tespitler else None,
    }
    if detay:
        sonuc["tespitler"] = [
            {
                "id": t["id"],
                "tur": t["tur"],
                "kutu": {k: round(t[k], 1) for k in ("x", "y", "genislik", "yukseklik")},
                "guven": round(t["guven"], 3),
                "puan": round(t["puan"], 2),
                "siddet": t["siddet"],
            }
            for t in tespitler
        ]
    return sonuc


class Depo:
    """Rapor kayıtları. Her işlem kendi bağlantısını açar; yazmalar kilitle sıralanır."""

    def __init__(self, yol: str | Path):
        self.yol = Path(yol)
        self._kilit = threading.Lock()
        with self._baglan() as b:
            db.tablolari_olustur(b)
            b.execute(
                """CREATE TABLE IF NOT EXISTS panel_ek (
                       rapor_id INTEGER PRIMARY KEY REFERENCES raporlar(id) ON DELETE CASCADE,
                       dosya_adi TEXT NOT NULL
                   )"""
            )

    def _baglan(self) -> sqlite3.Connection:
        return db.baglanti_olustur(self.yol)

    def _dosya_adi(self, b: sqlite3.Connection, rapor_id: int) -> str | None:
        satir = b.execute(
            "SELECT dosya_adi FROM panel_ek WHERE rapor_id = ?", (rapor_id,)
        ).fetchone()
        return satir["dosya_adi"] if satir else None

    def kaydet(self, rapor: Rapor, dosya_adi: str) -> int:
        with self._kilit, self._baglan() as b:
            rapor_id = db.rapor_kaydet(b, rapor)
            b.execute(
                "INSERT INTO panel_ek (rapor_id, dosya_adi) VALUES (?, ?)", (rapor_id, dosya_adi)
            )
            b.commit()
            return rapor_id

    def listele(self) -> list[dict]:
        with self._baglan() as b:
            return [
                rapor_json(db.rapor_getir(b, r["id"]), self._dosya_adi(b, r["id"]), detay=False)
                for r in db.rapor_listesi(b)
            ]

    def getir(self, rapor_id: int) -> dict | None:
        with self._baglan() as b:
            kayit = db.rapor_getir(b, rapor_id)
            return rapor_json(kayit, self._dosya_adi(b, rapor_id), detay=True) if kayit else None

    def kayitlar(self) -> list[dict]:
        """Öncelik hesabı için ``rapor_getir`` biçiminde tüm kayıtlar (tarihler yerel saat)."""
        with self._baglan() as b:
            kayitlar = [db.rapor_getir(b, r["id"]) for r in db.rapor_listesi(b)]
        for k in kayitlar:
            k["rapor"]["olusturma_tarihi"] = yerel_saat(k["rapor"]["olusturma_tarihi"])
        return kayitlar

    def dosya_adlari(self) -> dict[int, str]:
        """rapor id -> özgün dosya adı."""
        with self._baglan() as b:
            return {r["rapor_id"]: r["dosya_adi"] for r in b.execute("SELECT * FROM panel_ek")}

    def goruntu_yolu(self, rapor_id: int) -> Path | None:
        with self._baglan() as b:
            satir = b.execute("SELECT goruntu FROM raporlar WHERE id = ?", (rapor_id,)).fetchone()
        return Path(satir["goruntu"]) if satir else None

    def sil(self, rapor_id: int, goruntu_klasoru: Path | None = None) -> bool:
        """Raporu ve tespitlerini siler. Görüntü yalnızca ``goruntu_klasoru`` içindeyse silinir;
        CLI ile kaydedilen raporlarda kullanıcının özgün dosyasına dokunulmaz."""
        yol = self.goruntu_yolu(rapor_id)
        if yol is None:
            return False
        with self._kilit, self._baglan() as b:
            b.execute("DELETE FROM raporlar WHERE id = ?", (rapor_id,))
            b.commit()
        if goruntu_klasoru is not None and goruntu_klasoru.resolve() in yol.resolve().parents:
            yol.unlink(missing_ok=True)
        return True
