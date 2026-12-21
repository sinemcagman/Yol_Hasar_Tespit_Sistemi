"""FastAPI uygulaması: ``web/API_SOZLESMESI.md`` uç noktaları ve web panelinin sunulması.

Çalıştırma:
    uvicorn web.api:app                     # proje kökünden
    python -m yolhasar.api --port 8000

Veriler ``YOLHASAR_VERI`` klasöründe (varsayılan ``veritabani/``) tutulur:
``yolhasar.db`` SQLite dosyası ve ``goruntuler/`` altında yüklenen görüntüler. CLI'nin
``--kaydet`` seçeneği de aynı veritabanını kullandığı için komut satırından işlenen
görüntüler panelde görünür.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from yolhasar import __version__
from yolhasar.api.depo import Depo, guvenli_ad
from yolhasar.api.tespitci import ModelYoneticisi
from yolhasar.gps import gps_oku
from yolhasar.models import Konum
from yolhasar.oncelik import VARSAYILAN_BIRLESTIRME_M, csv_metni, oncelik_listesi
from yolhasar.preprocessing import yukle

PROJE_KOKU = Path(__file__).resolve().parents[3]
WEB_KLASORU = PROJE_KOKU / "web"
VARSAYILAN_VERI = PROJE_KOKU / "veritabani"
AZAMI_BOYUT = 20 * 1024 * 1024
IZINLI_TURLER = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
SAYFALAR = ("index.html", "yukle.html", "rapor.html", "oncelik.html")


class ApiHatasi(Exception):
    """Sözleşmedeki ``{"hata": "..."}`` gövdesiyle dönen hata."""

    def __init__(self, durum: int, mesaj: str):
        super().__init__(mesaj)
        self.durum = durum
        self.mesaj = mesaj


def _hata(durum: int, mesaj: str) -> JSONResponse:
    return JSONResponse({"hata": mesaj}, status_code=durum)


def _gps_guvenli(yol: Path) -> Konum | None:
    try:
        return gps_oku(yol)
    except Exception:  # noqa: BLE001 - bozuk EXIF tespiti engellemesin
        return None


def _konum_al(enlem: str | None, boylam: str | None) -> Konum | None:
    if not enlem and not boylam:
        return None
    try:
        return Konum(float(enlem), float(boylam))
    except (TypeError, ValueError):
        raise ApiHatasi(400, "Enlem/boylam geçersiz.") from None


def uygulama_olustur(
    veri_klasoru: str | Path | None = None,
    model: ModelYoneticisi | None = None,
    cors_kokenleri: list[str] | None = None,
) -> FastAPI:
    """Uygulamayı oluşturur. Testler geçici klasör ve sahte model verir."""

    veri = Path(veri_klasoru or os.environ.get("YOLHASAR_VERI") or VARSAYILAN_VERI)
    goruntu_klasoru = veri / "goruntuler"
    goruntu_klasoru.mkdir(parents=True, exist_ok=True)
    depo = Depo(veri / "yolhasar.db")
    model = model or ModelYoneticisi()

    app = FastAPI(
        title="Yol Hasar Tespit Sistemi API",
        version=__version__,
        description="Yol görüntülerinden YOLOv8 ile hasar tespiti, kayıt ve onarım önceliği.",
    )
    app.state.depo = depo
    app.state.model = model
    app.state.goruntu_klasoru = goruntu_klasoru

    kokenler = cors_kokenleri
    if kokenler is None and os.environ.get("YOLHASAR_CORS"):
        kokenler = [k.strip() for k in os.environ["YOLHASAR_CORS"].split(",") if k.strip()]
    if kokenler:
        app.add_middleware(
            CORSMiddleware, allow_origins=kokenler, allow_methods=["*"], allow_headers=["*"]
        )

    # --- Hata gövdeleri sözleşmeye uygun olsun ------------------------------------
    @app.exception_handler(ApiHatasi)
    async def _api_hatasi(_, h: ApiHatasi):
        return _hata(h.durum, h.mesaj)

    @app.exception_handler(StarletteHTTPException)
    async def _http_hatasi(_, h: StarletteHTTPException):
        mesaj = "Bulunamadı." if h.status_code == 404 else str(h.detail)
        return _hata(h.status_code, mesaj)

    @app.exception_handler(RequestValidationError)
    async def _dogrulama_hatasi(_, h: RequestValidationError):
        ilk = h.errors()[0] if h.errors() else {}
        if ilk.get("loc", [""])[0] == "path":  # /api/raporlar/abc gibi
            return _hata(404, "Rapor bulunamadı.")
        alan = ".".join(str(p) for p in ilk.get("loc", [])[1:]) or "istek"
        return _hata(400, f"Geçersiz alan: {alan}")

    # --- Uç noktalar ----------------------------------------------------------------
    @app.get("/api/saglik", tags=["sistem"])
    def saglik():
        return {"durum": "ok", "yontemler": model.yontemler(), "surum": __version__}

    @app.get("/api/raporlar", tags=["raporlar"])
    def raporlar():
        liste = depo.listele()
        return {"raporlar": liste, "toplam": len(liste)}

    @app.get("/api/raporlar/{rapor_id}", tags=["raporlar"])
    def rapor(rapor_id: int):
        detay = depo.getir(rapor_id)
        if detay is None:
            raise ApiHatasi(404, "Rapor bulunamadı.")
        return detay

    @app.get("/api/raporlar/{rapor_id}/goruntu", tags=["raporlar"])
    def rapor_goruntusu(rapor_id: int):
        yol = depo.goruntu_yolu(rapor_id)
        if yol is None or not yol.is_file():
            raise ApiHatasi(404, "Görüntü bulunamadı.")
        return FileResponse(yol, headers={"Cache-Control": "no-store"})

    @app.delete("/api/raporlar/{rapor_id}", status_code=204, tags=["raporlar"])
    def rapor_sil(rapor_id: int):
        if not depo.sil(rapor_id, goruntu_klasoru):
            raise ApiHatasi(404, "Rapor bulunamadı.")
        return Response(status_code=204)

    @app.post("/api/tespit", status_code=201, tags=["tespit"])
    def tespit(
        dosya: Annotated[UploadFile, File(description="JPEG/PNG/WebP, en fazla 20 MB")],
        enlem: Annotated[str | None, Form()] = None,
        boylam: Annotated[str | None, Form()] = None,
    ):
        # Senkron uç nokta: FastAPI bunu iş parçacığı havuzunda çalıştırır, model
        # çıkarımı olay döngüsünü kilitlemez.
        if dosya.content_type not in IZINLI_TURLER:
            raise ApiHatasi(415, "Yalnızca JPEG, PNG veya WebP görüntü yüklenebilir.")
        veri_baytlari = dosya.file.read(AZAMI_BOYUT + 1)
        if not veri_baytlari:
            raise ApiHatasi(400, "Görüntü dosyası boş.")
        if len(veri_baytlari) > AZAMI_BOYUT:
            raise ApiHatasi(413, "Dosya 20 MB'tan büyük olamaz.")
        elle_konum = _konum_al(enlem, boylam)

        hedef = goruntu_klasoru / f"{uuid.uuid4().hex}{IZINLI_TURLER[dosya.content_type]}"
        hedef.write_bytes(veri_baytlari)
        try:
            try:
                goruntu = yukle(hedef)
            except ValueError:
                raise ApiHatasi(400, "Görüntü çözülemedi.") from None
            sonuc = model.tespit(goruntu)
            if sonuc is None:
                raise ApiHatasi(
                    503, "YOLO modeli bu sunucuda yüklü değil. Kurulum: pip install -e .[ml]"
                )
            sonuc.goruntu = str(hedef)
            sonuc.konum = elle_konum or _gps_guvenli(hedef)
            rapor_id = depo.kaydet(sonuc, guvenli_ad(dosya.filename or ""))
        except Exception:
            hedef.unlink(missing_ok=True)
            raise
        return JSONResponse(depo.getir(rapor_id), status_code=201)

    def _oncelik_satirlari(birlestirme_m: float):
        return oncelik_listesi(depo.kayitlar(), birlestirme_m)

    @app.get("/api/oncelik", tags=["öncelik"])
    def oncelik(birlestirme_m: float = Query(VARSAYILAN_BIRLESTIRME_M, ge=0, le=500)):
        adlar = depo.dosya_adlari()
        satirlar = []
        for satir in _oncelik_satirlari(birlestirme_m):
            d = satir.sozluk()
            if "dosyalar" in d:
                d["dosyalar"] = [
                    adlar.get(i, ad)
                    for i, ad in zip(satir.rapor_idleri, d["dosyalar"], strict=True)
                ]
            satirlar.append(d)
        return {
            "olusturma_tarihi": datetime.now().isoformat(timespec="seconds"),
            "birlestirme_m": birlestirme_m,
            "satirlar": satirlar,
        }

    @app.get("/api/oncelik.csv", tags=["öncelik"])
    def oncelik_csv(birlestirme_m: float = Query(VARSAYILAN_BIRLESTIRME_M, ge=0, le=500)):
        ad = f"onarim_oncelik_{datetime.now():%Y%m%d}.csv"
        return Response(
            csv_metni(_oncelik_satirlari(birlestirme_m)).encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{ad}"'},
        )

    # --- Web paneli -------------------------------------------------------------------
    # Yalnızca sayfalar ve static/ sunulur; web/ içindeki .py ve .md dosyaları dışarı açılmaz.
    if WEB_KLASORU.is_dir():
        app.mount("/static", StaticFiles(directory=WEB_KLASORU / "static"), name="static")

        @app.get("/", include_in_schema=False)
        def ana_sayfa():
            return FileResponse(WEB_KLASORU / "index.html")

        for sayfa in SAYFALAR:
            app.add_api_route(
                f"/{sayfa}",
                (lambda s=sayfa: FileResponse(WEB_KLASORU / s)),
                include_in_schema=False,
            )

    return app
