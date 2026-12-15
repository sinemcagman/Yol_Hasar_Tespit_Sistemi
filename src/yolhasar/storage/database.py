"""SQLite veritabanı bağlantı işlemleri."""

from __future__ import annotations

import sqlite3
from pathlib import Path


PROJE_KOKU = Path(__file__).resolve().parents[3]
VERITABANI_YOLU = PROJE_KOKU / "veritabani" / "yolhasar.db"


def baglanti_olustur(
    veritabani_yolu: str | Path = VERITABANI_YOLU,
) -> sqlite3.Connection:
    """SQLite veritabanına bağlantı oluşturur."""

    yol = Path(veritabani_yolu)
    yol.parent.mkdir(parents=True, exist_ok=True)

    baglanti = sqlite3.connect(yol)
    baglanti.row_factory = sqlite3.Row

    baglanti.execute("PRAGMA foreign_keys = ON")

    return baglanti

def tablolari_olustur(baglanti: sqlite3.Connection) -> None:
    """Hasar raporu ve tespit tablolarını oluşturur."""

    baglanti.execute("""
        CREATE TABLE IF NOT EXISTS raporlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goruntu TEXT NOT NULL,
            genislik INTEGER NOT NULL,
            yukseklik INTEGER NOT NULL,
            enlem REAL,
            boylam REAL,
            olusturma_tarihi TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

    baglanti.execute("""
        CREATE TABLE IF NOT EXISTS tespitler (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rapor_id INTEGER NOT NULL,
            tur TEXT NOT NULL,
            x REAL NOT NULL,
            y REAL NOT NULL,
            genislik REAL NOT NULL,
            yukseklik REAL NOT NULL,
            guven REAL NOT NULL,
            puan REAL NOT NULL,
            siddet TEXT NOT NULL,

            FOREIGN KEY (rapor_id)
                REFERENCES raporlar(id)
                ON DELETE CASCADE
        )
    """)

    baglanti.commit()

def rapor_kaydet(baglanti: sqlite3.Connection, rapor) -> int:
    """Hasar raporunu ve rapora ait tespitleri veritabanına kaydeder."""

    if rapor.konum is not None:
        enlem = rapor.konum.enlem
        boylam = rapor.konum.boylam
    else:
        enlem = None
        boylam = None

    with baglanti:
        sonuc = baglanti.execute(
            """
            INSERT INTO raporlar
            (goruntu, genislik, yukseklik, enlem, boylam)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                rapor.goruntu,
                rapor.genislik,
                rapor.yukseklik,
                enlem,
                boylam,
            ),
        )

        rapor_id = sonuc.lastrowid

        for tespit in rapor.tespitler:
            baglanti.execute(
                """
                INSERT INTO tespitler
                (rapor_id, tur, x, y, genislik, yukseklik,
                 guven, puan, siddet)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rapor_id,
                    tespit.tur.value,
                    tespit.kutu.x,
                    tespit.kutu.y,
                    tespit.kutu.genislik,
                    tespit.kutu.yukseklik,
                    tespit.guven,
                    tespit.puan,
                    tespit.siddet.value,
                ),
            )

    return rapor_id

def rapor_listesi(baglanti: sqlite3.Connection) -> list:
    """Veritabanındaki raporları tarih sırasına göre listeler."""

    return baglanti.execute(
        """
        SELECT *
        FROM raporlar
        ORDER BY olusturma_tarihi DESC, id DESC
        """
    ).fetchall()

def rapor_getir(baglanti: sqlite3.Connection, rapor_id: int):
    """ID değerine göre raporu ve ona ait tespitleri getirir."""

    rapor = baglanti.execute(
        "SELECT * FROM raporlar WHERE id = ?",
        (rapor_id,),
    ).fetchone()

    if rapor is None:
        return None

    tespitler = baglanti.execute(
        "SELECT * FROM tespitler WHERE rapor_id = ?",
        (rapor_id,),
    ).fetchall()

    return {
        "rapor": dict(rapor),
        "tespitler": [dict(tespit) for tespit in tespitler],
    }