"""Eğitim sürerken Windows'un uykuya geçmesini engeller (güç ayarlarını DEĞİŞTİRMEDEN).

Video oynatıcıların kullandığı SetThreadExecutionState çağrısı: bu süreç yaşadıkça
sistem ve ekran açık kalır; süreç bitince Windows eski davranışına döner.
Not: Kapağı kapatmak / güç düğmesi yine uyutur. Fişe takılı tutun.

    python uyanik_tut.py --pid 12345    # o süreç bitene kadar uyanık tut
egit.py bunu kendi içinde otomatik çağırır.
"""
import argparse
import ctypes
import json
import sys
import time
from pathlib import Path

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002   # Modern Standby'lı laptoplarda ekran kapanınca uyuyor


def uykuyu_engelle() -> bool:
    if sys.platform != "win32":
        return False
    sonuc = ctypes.windll.kernel32.SetThreadExecutionState(
        ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
    return sonuc != 0


def uykuya_izin_ver() -> None:
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)


# --- Güç ayarları -------------------------------------------------------------
# SetThreadExecutionState ekranı AÇIK tutar ama zaten kapanmış ekranı açamaz; Modern
# Standby'a girmiş laptopta süreç ~2 saat sonra donduruldu. Bu yüzden eğitim süresince
# PRİZDEYKEN ekran kapanma ve uyku süresini 0 (asla) yapıp, bitince eski değere döneriz.
_GUC_AYARLARI = [("SUB_VIDEO", "VIDEOIDLE"), ("SUB_SLEEP", "STANDBYIDLE")]


def _ac_degeri_oku(alt_grup: str, ayar: str) -> int | None:
    import re
    import subprocess
    cikti = subprocess.run(["powercfg", "/q", "SCHEME_CURRENT", alt_grup, ayar],
                           capture_output=True, text=True, errors="replace").stdout
    # İlk "0x..." değer AC, ikincisi DC (dil bağımsız okumak için sadece sıraya bakıyoruz)
    degerler = re.findall(r":\s*(0x[0-9a-fA-F]{8})\s*$", cikti, flags=re.MULTILINE)
    return int(degerler[-2], 16) if len(degerler) >= 2 else None


def _ac_degeri_yaz(alt_grup: str, ayar: str, saniye: int) -> None:
    import subprocess
    subprocess.run(["powercfg", "/setacvalueindex", "SCHEME_CURRENT", alt_grup, ayar, str(saniye)],
                   check=False, capture_output=True)
    subprocess.run(["powercfg", "/setactive", "SCHEME_CURRENT"], check=False, capture_output=True)


YEDEK_DOSYASI = Path(__file__).resolve().parent / ".guc_ayarlari_yedek.json"


class Uyanik:
    """with Uyanik():  ... bloğu boyunca bilgisayar uyumaz, çıkınca her şey eski hâline döner.

    Asıl değerler YEDEK_DOSYASI'na yazılır: süreç öldürülürse bir sonraki çalıştırma
    0'ı 'eski değer' sanmaz, dosyadaki asıl değeri geri yükler."""

    def __init__(self) -> None:
        self._eski: dict[str, int] = {}

    def __enter__(self) -> "Uyanik":
        if sys.platform != "win32":
            return self
        if YEDEK_DOSYASI.exists():                         # önceki çalıştırma yarıda kalmış
            self._eski = json.loads(YEDEK_DOSYASI.read_text(encoding="utf-8"))
        else:
            for alt_grup, ayar in _GUC_AYARLARI:
                deger = _ac_degeri_oku(alt_grup, ayar)
                if deger is not None:
                    self._eski[f"{alt_grup}/{ayar}"] = deger
            YEDEK_DOSYASI.write_text(json.dumps(self._eski), encoding="utf-8")
        for anahtar in self._eski:
            _ac_degeri_yaz(*anahtar.split("/"), 0)
        uykuyu_engelle()
        return self

    def __exit__(self, *hata) -> None:
        for anahtar, deger in self._eski.items():
            _ac_degeri_yaz(*anahtar.split("/"), deger)
        YEDEK_DOSYASI.unlink(missing_ok=True)
        uykuya_izin_ver()

    @property
    def eski_ayarlar(self) -> dict:
        return {anahtar.split("/")[1]: saniye for anahtar, saniye in self._eski.items()}


def guc_ayarlarini_geri_yukle() -> None:
    """Eğitim elle öldürüldüyse:  python uyanik_tut.py --geri-yukle"""
    if not YEDEK_DOSYASI.exists():
        print("Yedek yok; ayarlar zaten normal.")
        return
    for anahtar, deger in json.loads(YEDEK_DOSYASI.read_text(encoding="utf-8")).items():
        _ac_degeri_yaz(*anahtar.split("/"), deger)
        print(f"{anahtar} -> {deger} sn")
    YEDEK_DOSYASI.unlink()


def surec_yasiyor_mu(pid: int) -> bool:
    SYNCHRONIZE, STILL_ACTIVE = 0x00100000, 259
    k32 = ctypes.windll.kernel32
    tutamac = k32.OpenProcess(0x1000 | SYNCHRONIZE, False, pid)   # QUERY_LIMITED_INFORMATION
    if not tutamac:
        return False
    kod = ctypes.c_ulong()
    k32.GetExitCodeProcess(tutamac, ctypes.byref(kod))
    k32.CloseHandle(tutamac)
    return kod.value == STILL_ACTIVE


def main() -> None:
    ayristirici = argparse.ArgumentParser(
        description="Bir süreç bitene kadar bilgisayarı uyanık tut")
    ayristirici.add_argument("--pid", type=int)
    ayristirici.add_argument("--geri-yukle", action="store_true",
                             help="yarıda kalan eğitimin değiştirdiği güç ayarlarını geri al")
    args = ayristirici.parse_args()
    if args.geri_yukle:
        guc_ayarlarini_geri_yukle()
        return
    if args.pid is None:
        ayristirici.error("--pid veya --geri-yukle gerekli")
    if not uykuyu_engelle():
        raise SystemExit("Uyku engellenemedi (sadece Windows).")
    print(f"PID {args.pid} çalıştıkça uyku engelli.", flush=True)
    try:
        while surec_yasiyor_mu(args.pid):
            time.sleep(30)
    finally:
        uykuya_izin_ver()
    print("Süreç bitti, uyku serbest.")


if __name__ == "__main__":
    main()
