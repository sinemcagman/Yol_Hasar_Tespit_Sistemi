"""Web paneli için geliştirme sunucusu.

Backend'in FastAPI servisi (ROADMAP PR 16) hazır olana kadar paneli çalıştırmak için
``API_SOZLESMESI.md`` dosyasındaki uç noktaları uygular. Yalnızca standart kütüphane
kullanır; veriyi projenin kendi SQLite katmanında (``yolhasar.storage``) tutar ve
yüklenen görüntülerde gerçek tespit (klasik yöntem, varsa YOLO) çalıştırır.

Kullanım:
    python web/gelistirme_sunucusu.py              # http://127.0.0.1:8000
    python web/gelistirme_sunucusu.py --port 8080
    python web/gelistirme_sunucusu.py --sifirla    # örnek verilerle baştan başla

FastAPI geldiğinde bu dosya silinebilir; panel aynı sözleşmeyle çalışmaya devam eder.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import shutil
import sqlite3
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from email.parser import BytesParser
from email.policy import HTTP
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

WEB_KLASORU = Path(__file__).resolve().parent
PROJE_KOKU = WEB_KLASORU.parent
sys.path.insert(0, str(PROJE_KOKU / "src"))

from yolhasar import __version__  # noqa: E402
from yolhasar.classical.pipeline import klasik_tespit  # noqa: E402
from yolhasar.gps import gps_oku  # noqa: E402
from yolhasar.models import HasarTuru, Konum, Kutu, Rapor  # noqa: E402
from yolhasar.oncelik import VARSAYILAN_BIRLESTIRME_M, csv_metni, oncelik_listesi  # noqa: E402
from yolhasar.preprocessing import kaydet, yukle  # noqa: E402
from yolhasar.storage import database as db  # noqa: E402

VERI_KLASORU = WEB_KLASORU / ".gelistirme"
GORUNTU_KLASORU = VERI_KLASORU / "goruntuler"
VERITABANI = VERI_KLASORU / "panel.db"
AZAMI_BOYUT = 20 * 1024 * 1024
IZINLI_TURLER = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}

# Windows kayıt defteri .js için yanlış tür döndürebiliyor; ES modülleri doğru tür ister.
ICERIK_TURLERI = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".md": "text/markdown; charset=utf-8",
}


class ApiHatasi(Exception):
    def __init__(self, durum: HTTPStatus, mesaj: str):
        super().__init__(mesaj)
        self.durum = durum
        self.mesaj = mesaj


# --- Tespit yöntemleri --------------------------------------------------------------


class Tespitciler:
    """Kullanılabilen tespit yöntemleri. YOLO, ``yolhasar.ml`` modülü ve modeli varsa açılır."""

    def __init__(self) -> None:
        self._yolo = None
        self._yolo_denendi = False
        self._kilit = threading.Lock()

    def _yolo_yukle(self):
        with self._kilit:
            if not self._yolo_denendi:
                self._yolo_denendi = True
                try:
                    from yolhasar.ml import YoloTespitci, yolo_kullanilabilir

                    if yolo_kullanilabilir():
                        self._yolo = YoloTespitci()
                except Exception as hata:  # noqa: BLE001 - YOLO isteğe bağlı
                    print(f"[bilgi] YOLO kullanılamıyor: {hata}")
            return self._yolo

    def yontemler(self) -> list[str]:
        return ["klasik", "yolo"] if self._yolo_yukle() else ["klasik"]

    def tespit(self, goruntu: np.ndarray, yontem: str) -> tuple[Rapor, str]:
        if yontem == "yolo":
            yolo = self._yolo_yukle()
            if yolo is None:
                raise ApiHatasi(
                    HTTPStatus.BAD_REQUEST,
                    "YOLO modeli bu sunucuda kullanılamıyor; klasik yöntemi seçin.",
                )
            return yolo.tespit(goruntu), "yolo"
        if yontem == "klasik":
            rapor, _ = klasik_tespit(goruntu)
            return rapor, "klasik"
        raise ApiHatasi(HTTPStatus.BAD_REQUEST, f"Bilinmeyen yöntem: {yontem}")


# --- Veritabanı ---------------------------------------------------------------------


class Depo:
    """``yolhasar.storage.database`` üzerine panelin ihtiyaç duyduğu sorgular.

    Backend tablolarında yöntem ve özgün dosya adı sütunu olmadığı için bunlar
    ``panel_ek`` yardımcı tablosunda tutulur.
    """

    def __init__(self, yol: Path):
        self._yol = yol
        self._kilit = threading.Lock()
        with self._baglan() as b:
            db.tablolari_olustur(b)
            b.execute(
                """CREATE TABLE IF NOT EXISTS panel_ek (
                       rapor_id INTEGER PRIMARY KEY REFERENCES raporlar(id) ON DELETE CASCADE,
                       dosya_adi TEXT NOT NULL,
                       yontem TEXT
                   )"""
            )

    def _baglan(self) -> sqlite3.Connection:
        return db.baglanti_olustur(self._yol)

    def bos_mu(self) -> bool:
        with self._baglan() as b:
            return b.execute("SELECT COUNT(*) FROM raporlar").fetchone()[0] == 0

    def kaydet(
        self, rapor: Rapor, dosya_adi: str, yontem: str | None, tarih: datetime | None = None
    ) -> int:
        with self._kilit, self._baglan() as b:
            rapor_id = db.rapor_kaydet(b, rapor)
            b.execute(
                "INSERT INTO panel_ek (rapor_id, dosya_adi, yontem) VALUES (?, ?, ?)",
                (rapor_id, dosya_adi, yontem),
            )
            if tarih is not None:
                b.execute(
                    "UPDATE raporlar SET olusturma_tarihi = ? WHERE id = ?",
                    (tarih.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), rapor_id),
                )
            b.commit()
            return rapor_id

    def _ek(self, b: sqlite3.Connection, rapor_id: int) -> dict:
        satir = b.execute("SELECT * FROM panel_ek WHERE rapor_id = ?", (rapor_id,)).fetchone()
        return dict(satir) if satir else {}

    def listele(self) -> list[dict]:
        with self._baglan() as b:
            sonuc = []
            for r in db.rapor_listesi(b):
                kayit = db.rapor_getir(b, r["id"])
                sonuc.append(_rapor_json(kayit, self._ek(b, r["id"]), detay=False))
            return sonuc

    def getir(self, rapor_id: int) -> dict | None:
        with self._baglan() as b:
            kayit = db.rapor_getir(b, rapor_id)
            return _rapor_json(kayit, self._ek(b, rapor_id), detay=True) if kayit else None

    def kayitlar(self) -> list[dict]:
        """``rapor_getir`` biçiminde tüm kayıtlar (öncelik hesabı için)."""
        with self._baglan() as b:
            return [db.rapor_getir(b, r["id"]) for r in db.rapor_listesi(b)]

    def ek_bilgiler(self) -> dict[int, str]:
        """rapor id -> özgün dosya adı."""
        with self._baglan() as b:
            return {r["rapor_id"]: r["dosya_adi"] for r in b.execute("SELECT * FROM panel_ek")}

    def goruntu_yolu(self, rapor_id: int) -> Path | None:
        with self._baglan() as b:
            satir = b.execute("SELECT goruntu FROM raporlar WHERE id = ?", (rapor_id,)).fetchone()
        return Path(satir["goruntu"]) if satir else None

    def sil(self, rapor_id: int) -> bool:
        yol = self.goruntu_yolu(rapor_id)
        if yol is None:
            return False
        with self._kilit, self._baglan() as b:
            b.execute("DELETE FROM raporlar WHERE id = ?", (rapor_id,))
            b.commit()
        yol.unlink(missing_ok=True)
        return True


def _iso(tarih: str) -> str:
    """SQLite ``CURRENT_TIMESTAMP`` UTC yazar; sözleşme yerel saat ister."""
    utc = datetime.fromisoformat(tarih).replace(tzinfo=timezone.utc)
    return utc.astimezone().replace(tzinfo=None).isoformat(timespec="seconds")


def _rapor_json(kayit: dict, ek: dict, detay: bool) -> dict:
    r = kayit["rapor"]
    tespitler = sorted(kayit["tespitler"], key=lambda t: t["puan"], reverse=True)
    tur_sayilari: dict[str, int] = {}
    for t in tespitler:
        tur_sayilari[t["tur"]] = tur_sayilari.get(t["tur"], 0) + 1
    en_yuksek = tespitler[0] if tespitler else None
    konum = (
        {"enlem": r["enlem"], "boylam": r["boylam"]}
        if r["enlem"] is not None and r["boylam"] is not None
        else None
    )
    sonuc = {
        "id": r["id"],
        "dosya_adi": ek.get("dosya_adi") or Path(r["goruntu"]).name,
        "goruntu_url": f"/api/raporlar/{r['id']}/goruntu",
        "genislik": r["genislik"],
        "yukseklik": r["yukseklik"],
        "konum": konum,
        "olusturma_tarihi": _iso(r["olusturma_tarihi"]),
        "yontem": ek.get("yontem"),
        "tespit_sayisi": len(tespitler),
        "tur_sayilari": tur_sayilari,
        "en_yuksek_siddet": _en_yuksek_siddet(tespitler),
        "en_yuksek_puan": round(en_yuksek["puan"], 2) if en_yuksek else None,
    }
    if detay:
        sonuc["tespitler"] = [
            {
                "id": t["id"],
                "tur": t["tur"],
                "kutu": {
                    "x": round(t["x"], 1),
                    "y": round(t["y"], 1),
                    "genislik": round(t["genislik"], 1),
                    "yukseklik": round(t["yukseklik"], 1),
                },
                "guven": round(t["guven"], 3),
                "puan": round(t["puan"], 2),
                "siddet": t["siddet"],
            }
            for t in tespitler
        ]
    return sonuc


_SIDDET_SIRASI = ["dusuk", "orta", "yuksek", "kritik"]


def _en_yuksek_siddet(tespitler: list[dict]) -> str | None:
    if not tespitler:
        return None
    return max((t["siddet"] for t in tespitler), key=_SIDDET_SIRASI.index)


# --- Örnek veri ---------------------------------------------------------------------


def _asfalt(rng: np.random.Generator, g: int = 960, y: int = 640) -> np.ndarray:
    taban = rng.normal(92, 18, (y, g)).astype(np.float32)
    taban = cv2.GaussianBlur(taban, (3, 3), 0)
    egim = np.linspace(-10, 12, g, dtype=np.float32)[None, :]
    img = np.clip(taban + egim, 0, 255).astype(np.uint8)
    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    for yy in range(-40, y, 140):  # kesik şerit çizgisi
        cv2.rectangle(img, (g // 2 - 6, yy), (g // 2 + 6, yy + 70), (205, 205, 200), -1)
    return img


def _catlak(img, rng, x0, y0, uzunluk, yatay: bool) -> Kutu:
    noktalar = []
    for i in range(14):
        ilerleme = i * uzunluk / 13
        sapma = rng.normal(0, 7)
        noktalar.append((x0 + ilerleme, y0 + sapma) if yatay else (x0 + sapma, y0 + ilerleme))
    pts = np.array(noktalar, dtype=np.int32)
    cv2.polylines(img, [pts], False, (28, 28, 30), 3, cv2.LINE_AA)
    x, y, w, h = cv2.boundingRect(pts)
    return Kutu(x - 6, y - 6, w + 12, h + 12)


def _timsah(img, rng, x0, y0, g, y) -> Kutu:
    for _ in range(26):
        p1 = (int(x0 + rng.uniform(0, g)), int(y0 + rng.uniform(0, y)))
        p2 = (int(p1[0] + rng.normal(0, 30)), int(p1[1] + rng.normal(0, 30)))
        cv2.line(img, p1, p2, (30, 30, 32), 2, cv2.LINE_AA)
    return Kutu(x0 - 10, y0 - 10, g + 20, y + 20)


def _cukur(img, rng, cx, cy, rx, ry) -> Kutu:
    cv2.ellipse(img, (cx, cy), (rx + 6, ry + 5), 0, 0, 360, (70, 70, 72), -1, cv2.LINE_AA)
    cv2.ellipse(img, (cx, cy), (rx, ry), 0, 0, 360, (22, 22, 25), -1, cv2.LINE_AA)
    cv2.ellipse(img, (cx - rx // 4, cy - ry // 4), (rx // 3, ry // 4), 0, 0, 360,
                (45, 45, 50), -1, cv2.LINE_AA)
    return Kutu(cx - rx - 8, cy - ry - 7, 2 * rx + 16, 2 * ry + 14)


# (dosya adı, konum veya None, gün önce, çizilecek hasarlar)
_ORNEKLER = [
    ("kizilay_01.jpg", (39.92077, 32.85411), 0, ["D40+", "D00"]),
    ("kizilay_02.jpg", (39.92091, 32.85428), 0, ["D40"]),
    ("ataturk_blv_03.jpg", (39.91390, 32.85320), 1, ["D20", "D10"]),
    ("tunali_04.jpg", (39.90652, 32.86014), 1, ["D00"]),
    ("esat_05.jpg", (39.90780, 32.87010), 2, ["D10", "D10"]),
    ("cankaya_06.jpg", (39.89310, 32.86120), 3, ["D40", "D20"]),
    ("ulus_07.jpg", (39.94180, 32.85440), 3, ["D00", "D10"]),
    ("sihhiye_08.jpg", (39.93060, 32.85920), 4, ["D20"]),
    ("balgat_09.jpg", (39.90470, 32.82110), 5, ["D40+"]),
    ("emek_10.jpg", (39.91750, 32.82800), 6, ["D00"]),
    ("cebeci_11.jpg", (39.93210, 32.88030), 7, []),
    ("dikmen_12.jpg", (39.88370, 32.85090), 8, ["D20", "D40+", "D00"]),
    ("konumsuz_13.jpg", None, 2, ["D10"]),
    ("konumsuz_14.jpg", None, 9, ["D00", "D20"]),
]


def ornek_veri_yukle(depo: Depo) -> None:
    rng = np.random.default_rng(7)
    simdi = datetime.now().replace(second=0, microsecond=0)
    for dosya_adi, konum, gun, hasarlar in _ORNEKLER:
        img = _asfalt(rng)
        rapor = Rapor(dosya_adi, img.shape[1], img.shape[0],
                      Konum(*konum) if konum else None)
        for i, kod in enumerate(hasarlar):
            sol = 90 + i * 280
            if kod == "D00":
                kutu = _catlak(img, rng, sol + 60, 80, 420, yatay=False)
            elif kod == "D10":
                kutu = _catlak(img, rng, sol, 200 + i * 120, 250, yatay=True)
            elif kod == "D20":
                kutu = _timsah(img, rng, sol, 300, 210, 170)
            else:  # "D40+" büyük çukur
                buyuk = kod.endswith("+")
                rx = int(rng.integers(150, 175)) if buyuk else int(rng.integers(45, 110))
                kutu = _cukur(img, rng, sol + 130, 420, rx, int(rx * 0.6))
            guven = float(rng.uniform(0.86, 0.95) if kod.endswith("+") else rng.uniform(0.55, 0.9))
            rapor.ekle(HasarTuru(kod.rstrip("+")), kutu, guven)
        hedef = GORUNTU_KLASORU / f"ornek_{uuid.uuid4().hex[:8]}.jpg"
        kaydet(img, hedef)
        rapor.goruntu = str(hedef)
        saat = timedelta(days=gun, hours=int(rng.integers(0, 9)), minutes=int(rng.integers(0, 59)))
        depo.kaydet(rapor, dosya_adi, None, simdi - saat)  # örnek veri: yöntem yok


# --- Çok parçalı form ---------------------------------------------------------------


def form_coz(icerik_turu: str, govde: bytes) -> tuple[dict[str, str], dict[str, tuple]]:
    """multipart/form-data gövdesini (alanlar, dosyalar) olarak ayrıştırır.

    Python 3.13 ile ``cgi`` modülü kaldırıldığı için ``email`` ayrıştırıcısı kullanılır.
    """
    if not icerik_turu.startswith("multipart/form-data"):
        raise ApiHatasi(HTTPStatus.BAD_REQUEST, "Form multipart/form-data olmalı.")
    mesaj = BytesParser(policy=HTTP).parsebytes(
        f"Content-Type: {icerik_turu}\r\n\r\n".encode() + govde
    )
    alanlar: dict[str, str] = {}
    dosyalar: dict[str, tuple] = {}
    for parca in mesaj.iter_parts():
        ad = parca.get_param("name", header="content-disposition")
        if not ad:
            continue
        veri = parca.get_payload(decode=True) or b""
        dosya_adi = parca.get_filename()
        if dosya_adi is not None:
            dosyalar[ad] = (dosya_adi, parca.get_content_type(), veri)
        else:
            alanlar[ad] = veri.decode("utf-8", errors="replace").strip()
    return alanlar, dosyalar


def _konum_al(alanlar: dict[str, str]) -> Konum | None:
    enlem, boylam = alanlar.get("enlem"), alanlar.get("boylam")
    if not enlem and not boylam:
        return None
    try:
        return Konum(float(enlem), float(boylam))
    except (TypeError, ValueError):
        raise ApiHatasi(HTTPStatus.BAD_REQUEST, "Enlem/boylam geçersiz.") from None


def _guvenli_ad(ad: str) -> str:
    ad = Path(ad.replace("\\", "/")).name
    return re.sub(r"[^\w.\-]+", "_", ad)[:120] or "goruntu"


# --- HTTP ---------------------------------------------------------------------------


class Isleyici(BaseHTTPRequestHandler):
    depo: Depo
    tespitciler: Tespitciler
    server_version = "YolHasarGelistirme/1.0"

    def log_message(self, format, *args):  # noqa: A002 - üst sınıf imzası
        if not self.path.startswith("/static/"):
            sys.stderr.write(f"{self.command} {self.path} -> {args[1] if len(args) > 1 else ''}\n")

    # Yanıt yardımcıları
    def _gonder(self, durum: int, govde: bytes, tur: str, ek: dict | None = None) -> None:
        self.send_response(durum)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (ek or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(govde)

    def _json(self, veri, durum: int = 200) -> None:
        govde = json.dumps(veri, ensure_ascii=False).encode("utf-8")
        self._gonder(durum, govde, "application/json; charset=utf-8")

    def _hata(self, durum: HTTPStatus, mesaj: str) -> None:
        self._json({"hata": mesaj}, durum)

    def _calistir(self, islem) -> None:
        try:
            islem()
        except ApiHatasi as h:
            self._hata(h.durum, h.mesaj)
        except Exception as h:  # noqa: BLE001 - sunucu ayakta kalsın
            print(f"[hata] {type(h).__name__}: {h}", file=sys.stderr)
            self._hata(HTTPStatus.INTERNAL_SERVER_ERROR, "Sunucuda beklenmeyen bir hata oluştu.")

    def _rapor_id(self, parca: str) -> int:
        if not parca.isdigit():
            raise ApiHatasi(HTTPStatus.NOT_FOUND, "Rapor bulunamadı.")
        return int(parca)

    # Yönlendirme
    def do_GET(self) -> None:  # noqa: N802
        self._calistir(self._get)

    do_HEAD = do_GET

    def do_POST(self) -> None:  # noqa: N802
        self._calistir(self._post)

    def do_DELETE(self) -> None:  # noqa: N802
        self._calistir(self._delete)

    def _get(self) -> None:
        url = urlparse(self.path)
        parcalar = [p for p in url.path.split("/") if p]
        if not parcalar or parcalar[0] != "api":
            return self._statik(url.path)
        yol = parcalar[1:]
        if yol == ["saglik"]:
            return self._json(
                {"durum": "ok", "yontemler": self.tespitciler.yontemler(), "surum": __version__}
            )
        if yol == ["raporlar"]:
            raporlar = self.depo.listele()
            return self._json({"raporlar": raporlar, "toplam": len(raporlar)})
        if len(yol) == 2 and yol[0] == "raporlar":
            rapor = self.depo.getir(self._rapor_id(yol[1]))
            if rapor is None:
                raise ApiHatasi(HTTPStatus.NOT_FOUND, "Rapor bulunamadı.")
            return self._json(rapor)
        if len(yol) == 3 and yol[0] == "raporlar" and yol[2] == "goruntu":
            dosya = self.depo.goruntu_yolu(self._rapor_id(yol[1]))
            if dosya is None or not dosya.exists():
                raise ApiHatasi(HTTPStatus.NOT_FOUND, "Görüntü bulunamadı.")
            tur = mimetypes.guess_type(dosya.name)[0] or "application/octet-stream"
            return self._gonder(200, dosya.read_bytes(), tur)
        if yol and yol[0] in ("oncelik", "oncelik.csv"):
            return self._oncelik(yol[0], parse_qs(url.query))
        raise ApiHatasi(HTTPStatus.NOT_FOUND, "Uç nokta bulunamadı.")

    def _oncelik(self, uc: str, sorgu: dict) -> None:
        try:
            mesafe = float(sorgu.get("birlestirme_m", [VARSAYILAN_BIRLESTIRME_M])[0])
        except ValueError:
            raise ApiHatasi(HTTPStatus.BAD_REQUEST, "birlestirme_m sayı olmalı.") from None
        if not 0 <= mesafe <= 500:
            raise ApiHatasi(HTTPStatus.BAD_REQUEST, "birlestirme_m 0 ile 500 arasında olmalı.")
        kayitlar = self.depo.kayitlar()
        for k in kayitlar:  # tarihleri yerel saate çevir
            k["rapor"]["olusturma_tarihi"] = _iso(k["rapor"]["olusturma_tarihi"])
        satirlar = oncelik_listesi(kayitlar, mesafe)
        ekler = self.depo.ek_bilgiler()
        if uc == "oncelik.csv":
            ad = f"onarim_oncelik_{datetime.now():%Y%m%d}.csv"
            return self._gonder(
                200, csv_metni(satirlar).encode("utf-8"), "text/csv; charset=utf-8",
                {"Content-Disposition": f'attachment; filename="{ad}"'},
            )
        sozlukler = []
        for satir in satirlar:
            d = satir.sozluk()
            d["dosyalar"] = [ekler.get(i, ad) for i, ad in zip(satir.rapor_idleri, d["dosyalar"],
                                                              strict=True)]
            sozlukler.append(d)
        self._json({
            "olusturma_tarihi": datetime.now().isoformat(timespec="seconds"),
            "birlestirme_m": mesafe,
            "satirlar": sozlukler,
        })

    def _post(self) -> None:
        if urlparse(self.path).path.rstrip("/") != "/api/tespit":
            raise ApiHatasi(HTTPStatus.NOT_FOUND, "Uç nokta bulunamadı.")
        uzunluk = int(self.headers.get("Content-Length") or 0)
        if uzunluk <= 0:
            raise ApiHatasi(HTTPStatus.BAD_REQUEST, "Görüntü dosyası gönderilmedi.")
        if uzunluk > AZAMI_BOYUT + 64 * 1024:
            raise ApiHatasi(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Dosya 20 MB'tan büyük olamaz.")
        alanlar, dosyalar = form_coz(self.headers.get("Content-Type", ""),
                                     self.rfile.read(uzunluk))
        if "dosya" not in dosyalar:
            raise ApiHatasi(HTTPStatus.BAD_REQUEST, "'dosya' alanında görüntü bekleniyor.")
        ad, tur, veri = dosyalar["dosya"]
        if tur not in IZINLI_TURLER:
            raise ApiHatasi(HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                            "Yalnızca JPEG, PNG veya WebP görüntü yüklenebilir.")
        if len(veri) > AZAMI_BOYUT:
            raise ApiHatasi(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Dosya 20 MB'tan büyük olamaz.")

        hedef = GORUNTU_KLASORU / f"{uuid.uuid4().hex}{IZINLI_TURLER[tur]}"
        hedef.write_bytes(veri)
        try:
            try:
                goruntu = yukle(hedef)
            except ValueError:
                raise ApiHatasi(HTTPStatus.BAD_REQUEST, "Görüntü çözülemedi.") from None
            rapor, yontem = self.tespitciler.tespit(goruntu, alanlar.get("yontem") or "yolo")
            rapor.goruntu = str(hedef)
            rapor.konum = _konum_al(alanlar) or _gps_guvenli(hedef)
            rapor_id = self.depo.kaydet(rapor, _guvenli_ad(ad), yontem)
        except Exception:
            hedef.unlink(missing_ok=True)
            raise
        self._json(self.depo.getir(rapor_id), HTTPStatus.CREATED)

    def _delete(self) -> None:
        parcalar = [p for p in urlparse(self.path).path.split("/") if p]
        if len(parcalar) != 3 or parcalar[:2] != ["api", "raporlar"]:
            raise ApiHatasi(HTTPStatus.NOT_FOUND, "Uç nokta bulunamadı.")
        if not self.depo.sil(self._rapor_id(parcalar[2])):
            raise ApiHatasi(HTTPStatus.NOT_FOUND, "Rapor bulunamadı.")
        self.send_response(HTTPStatus.NO_CONTENT)
        self.end_headers()

    def _statik(self, yol: str) -> None:
        if yol in ("", "/"):
            yol = "/index.html"
        hedef = (WEB_KLASORU / yol.lstrip("/")).resolve()
        izinli = hedef.suffix in ICERIK_TURLERI or hedef.suffix in (".png", ".ico")
        if (
            WEB_KLASORU not in hedef.parents
            or not hedef.is_file()
            or not izinli
            or VERI_KLASORU in hedef.parents
            or hedef.suffix == ".py"
        ):
            self._gonder(404, "Sayfa bulunamadı".encode(), "text/plain; charset=utf-8")
            return
        tur = ICERIK_TURLERI.get(hedef.suffix) or mimetypes.guess_type(hedef.name)[0]
        self._gonder(200, hedef.read_bytes(), tur or "application/octet-stream")


def _gps_guvenli(yol: Path) -> Konum | None:
    try:
        return gps_oku(yol)
    except Exception:  # noqa: BLE001 - bozuk EXIF tespiti engellemesin
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description="Yol Hasar web paneli geliştirme sunucusu")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--sifirla", action="store_true", help="veritabanını silip örnek veri yükle")
    ap.add_argument("--ornek-yok", action="store_true", help="boş veritabanıyla başla")
    a = ap.parse_args()

    if a.sifirla and VERI_KLASORU.exists():
        shutil.rmtree(VERI_KLASORU)
    GORUNTU_KLASORU.mkdir(parents=True, exist_ok=True)

    depo = Depo(VERITABANI)
    if depo.bos_mu() and not a.ornek_yok:
        ornek_veri_yukle(depo)
        print(f"[bilgi] {len(_ORNEKLER)} örnek rapor yüklendi.")

    Isleyici.depo = depo
    Isleyici.tespitciler = Tespitciler()
    sunucu = ThreadingHTTPServer((a.host, a.port), Isleyici)
    print(f"Panel: http://{a.host}:{a.port}/   (durdurmak için Ctrl+C)")
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.server_close()


if __name__ == "__main__":
    main()
