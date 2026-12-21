"""FastAPI giriş noktası: ``uvicorn web.api:app`` (proje kökünden).

Uygulamanın kendisi ``yolhasar.api`` paketindedir; uç noktalar ``web/API_SOZLESMESI.md``
sözleşmesini doğrudan uygular. Bu dosya, ilk FastAPI entegrasyonundaki
``uvicorn web.api:app`` komutunun çalışmaya devam etmesi için duruyor.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from yolhasar.api import uygulama_olustur  # noqa: E402

app = uygulama_olustur()
