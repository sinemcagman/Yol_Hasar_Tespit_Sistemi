"""``python -m yolhasar.api`` ile API'yi ve web panelini başlatır."""

from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path


def main() -> None:
    from yolhasar.api.uygulama import VARSAYILAN_VERI

    ap = argparse.ArgumentParser(description="Yol Hasar Tespit Sistemi API ve web paneli")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--veri", type=Path, default=None, help="veri klasörü (YOLHASAR_VERI)")
    ap.add_argument("--sifirla", action="store_true", help="tüm kayıtları ve görüntüleri sil")
    ap.add_argument("--yeniden-yukle", action="store_true", help="kod değişince yeniden başlat")
    a = ap.parse_args()

    veri = a.veri or Path(os.environ.get("YOLHASAR_VERI") or VARSAYILAN_VERI)
    if a.sifirla and veri.exists():
        shutil.rmtree(veri)
    os.environ["YOLHASAR_VERI"] = str(veri)

    import uvicorn

    print(f"Panel: http://{a.host}:{a.port}/   API belgeleri: http://{a.host}:{a.port}/docs")
    uvicorn.run(
        "yolhasar.api.uygulama:uygulama_olustur",
        factory=True,
        host=a.host,
        port=a.port,
        reload=a.yeniden_yukle,
    )


if __name__ == "__main__":
    main()
