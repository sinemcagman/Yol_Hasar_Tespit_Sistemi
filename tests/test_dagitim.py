"""Docker imajının dayandığı yolların ve giriş noktasının doğruluğu.

İmaj CI'da derlenmiyor; bu testler Dockerfile'daki varsayımlar kod değişince
bozulursa haber verir.
"""

import re
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
DOCKERFILE = (KOK / "Dockerfile").read_text(encoding="utf-8")


def test_kopyalanan_klasorler_var():
    for kaynak in re.findall(r"^COPY (\S+) ", DOCKERFILE, flags=re.M):
        assert (KOK / kaynak).exists(), kaynak


def test_varsayilan_model_imaja_kopyalaniyor():
    from yolhasar.ml.cikarim import VARSAYILAN_MODEL

    goreli = VARSAYILAN_MODEL.relative_to(KOK).parent.as_posix()
    assert f"COPY {goreli} " in DOCKERFILE


def test_panel_klasoru_proje_kokune_gore():
    from yolhasar.api.uygulama import PROJE_KOKU, WEB_KLASORU

    assert PROJE_KOKU == KOK and WEB_KLASORU == KOK / "web"
    assert "PYTHONPATH=/uygulama/src" in DOCKERFILE  # paket kurulursa PROJE_KOKU bozulur


def test_cmd_fabrikayi_gosteriyor(tmp_path):
    import importlib

    hedef = re.search(r'"([\w.]+):(\w+)", "--factory"', DOCKERFILE)
    assert hedef, "CMD uvicorn fabrika hedefi bulunamadı"
    modul, ad = hedef.groups()
    fabrika = getattr(importlib.import_module(modul), ad)
    assert fabrika(veri_klasoru=tmp_path).title == "Yol Hasar Tespit Sistemi API"


def test_requirements_api_bagimliliklarini_iceriyor():
    gereksinim = (KOK / "requirements.txt").read_text(encoding="utf-8")
    for paket in ("fastapi", "uvicorn", "python-multipart"):
        assert paket in gereksinim
