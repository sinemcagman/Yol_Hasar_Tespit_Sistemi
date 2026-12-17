"""SQLite veritabanı bağlantı işlemleri."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from yolhasar.models import (
    HasarTuru,
    Konum,
    Kutu,
    Rapor,
    Siddet,
    Tespit,
)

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
            olusturma_tarihi TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            yontem TEXT NOT NULL DEFAULT 'yolo',
            model TEXT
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

    sutunlar = {
        satir["name"]
        for satir in baglanti.execute("PRAGMA table_info(raporlar)").fetchall()
    }

    if "yontem" not in sutunlar:
        baglanti.execute("ALTER TABLE raporlar ADD COLUMN yontem TEXT NOT NULL DEFAULT 'yolo'")

    if "model" not in sutunlar:
        baglanti.execute("ALTER TABLE raporlar ADD COLUMN model TEXT")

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
            (goruntu, genislik, yukseklik, enlem, boylam, yontem, model)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rapor.goruntu,
                rapor.genislik,
                rapor.yukseklik,
                enlem,
                boylam,
                rapor.yontem,
                rapor.model,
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
        "SELECT * FROM tespitler WHERE rapor_id = ? ORDER BY puan DESC, id",
        (rapor_id,),
    ).fetchall()

    return {
        "rapor": dict(rapor),
        "tespitler": [dict(tespit) for tespit in tespitler],
    }
def rapor_nesnesi(
    baglanti: sqlite3.Connection,
    rapor_id: int,
) -> Rapor | None:
    """Veritabanındaki kaydı Rapor nesnesine dönüştürür."""

    kayit = rapor_getir(baglanti, rapor_id)

    if kayit is None:
        return None

    veri = kayit["rapor"]

    konum = None
    if veri["enlem"] is not None and veri["boylam"] is not None:
        konum = Konum(
            enlem=veri["enlem"],
            boylam=veri["boylam"],
        )

    tespitler = []

    for satir in kayit["tespitler"]:
        tespitler.append(
            Tespit(
                tur=HasarTuru(satir["tur"]),
                kutu=Kutu(
                    x=satir["x"],
                    y=satir["y"],
                    genislik=satir["genislik"],
                    yukseklik=satir["yukseklik"],
                ),
                guven=satir["guven"],
                puan=satir["puan"],
                siddet=Siddet(satir["siddet"]),
            )
        )

    return Rapor(
        goruntu=veri["goruntu"],
        genislik=veri["genislik"],
        yukseklik=veri["yukseklik"],
        konum=konum,
        tespitler=tespitler,
        yontem=veri["yontem"],
        model=veri["model"],
    )
def hasarlari_listele(
    baglanti: sqlite3.Connection,
    min_siddet: str | None = None,
    yontem: str | None = None,
) -> list:
    """Hasar tespitlerini şiddet ve yönteme göre filtreler."""

    sorgu = """
        SELECT t.*, r.goruntu, r.yontem, r.model
        FROM tespitler t
        JOIN raporlar r ON t.rapor_id = r.id
        WHERE 1 = 1
    """

    parametreler = []

    if min_siddet is not None:
        sorgu += """
            AND CASE t.siddet
                WHEN 'dusuk' THEN 0
                WHEN 'orta' THEN 1
                WHEN 'yuksek' THEN 2
                WHEN 'kritik' THEN 3
            END >= ?
        """
        siralar = {
            "dusuk": 0,
            "orta": 1,
            "yuksek": 2,
            "kritik": 3,
        }

        if min_siddet not in siralar:
            raise ValueError("Geçersiz şiddet seviyesi.")

        parametreler.append(siralar[min_siddet])

    if yontem is not None:
        if yontem != "yolo":
            raise ValueError("Geçersiz tespit yöntemi.")

        sorgu += " AND r.yontem = ?"
        parametreler.append(yontem)

    sorgu += " ORDER BY t.puan DESC"

    return baglanti.execute(sorgu, parametreler).fetchall()
