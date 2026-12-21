
"""FastAPI katmanı - mevcut geliştirme sunucusunu API olarak sunar."""

from contextlib import asynccontextmanager
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import FastAPI, Request as FastAPIRequest
from fastapi.responses import Response

WEB_DIR = Path(__file__).resolve().parent
SUNUCU_DOSYASI = WEB_DIR / "gelistirme_sunucusu.py"

ARKA_PORT = 8765
ARKA_ADRES = f"http://127.0.0.1:{ARKA_PORT}"

arka_sunucu = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global arka_sunucu

    arka_sunucu = subprocess.Popen(
        [
            sys.executable,
            str(SUNUCU_DOSYASI),
            "--port",
            str(ARKA_PORT),
        ],
        cwd=WEB_DIR.parent,
    )

    for _ in range(30):
        if arka_sunucu.poll() is not None:
            raise RuntimeError("Geliştirme sunucusu başlatılamadı.")

        try:
            with urlopen(f"{ARKA_ADRES}/api/saglik", timeout=1):
                break
        except (URLError, TimeoutError):
            time.sleep(0.5)
    else:
        arka_sunucu.terminate()
        raise RuntimeError("Geliştirme sunucusuna bağlanılamadı.")

    yield

    arka_sunucu.terminate()
    try:
        arka_sunucu.wait(timeout=5)
    except subprocess.TimeoutExpired:
        arka_sunucu.kill()


app = FastAPI(
    title="Yol Hasar Tespit Sistemi API",
    version="0.1.0",
    lifespan=lifespan,
)


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
)
async def istek_yonlendir(
    path: str,
    request: FastAPIRequest,
):
    hedef = f"{ARKA_ADRES}/{path}"

    if request.url.query:
        hedef += f"?{request.url.query}"

    govde = await request.body()

    basliklar = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {
            "host",
            "connection",
            "content-length",
        }
    }

    yonlendirilen_istek = Request(
        hedef,
        data=govde if govde else None,
        headers=basliklar,
        method=request.method,
    )

    try:
        with urlopen(yonlendirilen_istek, timeout=120) as sonuc:
            return Response(
                content=sonuc.read(),
                status_code=sonuc.status,
                headers={
                    key: value
                    for key, value in sonuc.headers.items()
                    if key.lower() not in {
                        "transfer-encoding",
                        "connection",
                        "content-length",
                    }
                },
            )

    except HTTPError as hata:
        return Response(
            content=hata.read(),
            status_code=hata.code,
            headers={
                key: value
                for key, value in hata.headers.items()
                if key.lower() not in {
                    "transfer-encoding",
                    "connection",
                    "content-length",
                }
            },
        )
