"""RDD2022'yi FigShare'deki 13 GB'lık tek zip'ten PARÇA PARÇA indirir.

Neden böyle?  Ülke bazlı S3 bağlantıları artık "Access Denied" veriyor; FigShare'de
ise tek bir 13 GB arşiv var. Zip dosyasının sonunda bir "içindekiler" (central
directory) bulunur. HTTP Range isteğiyle önce sadece o kısmı okuyup, sonra yalnız
seçtiğimiz ülkelerin iç zip'lerini indiriyoruz (arşivde her ülke ayrı bir zip,
sıkıştırılmadan duruyor) -> 4 ülke için ~2.3 GB yeter. Sonra yalnız train/ açılır.

Kullanım:
    python veri_indir.py --listele
    python veri_indir.py                       # ayarlar.ULKELER içindekiler
    python veri_indir.py --ulkeler Czech India
"""
import argparse
import io
import logging
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from ayarlar import HAM_KLASOR, ULKELER, ZIP_KLASORU

FIGSHARE_URL = "https://ndownloader.figshare.com/files/38030910"
OKUMA_PARCASI = 8 * 1024 * 1024    # tek istekte 8 MB al, küçük okumaları tamponla

log = logging.getLogger("veri_indir")


class IndirmeHatasi(Exception):
    """Uzak arşive ulaşılamadığında fırlatılır (5. hafta: özel istisna)."""


class UzakDosya(io.RawIOBase):
    """HTTP üzerindeki bir dosyayı, zipfile'ın açabileceği 'seek'lenebilir dosya gibi gösterir."""

    def __init__(self, url: str):
        self._ilk_url = url
        self._url = self._yonlendirmeyi_coz()
        self._konum = 0
        self._tampon_bas = 0
        self._tampon = b""
        self.boyut = self._boyutu_ogren()
        self.istek_sayisi = 0

    def _yonlendirmeyi_coz(self) -> str:
        # FigShare süreli (imzalı) bir adrese yönlendiriyor; süresi dolarsa yeniden çözeriz.
        istek = urllib.request.Request(self._ilk_url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(istek, timeout=60) as yanit:
            return yanit.geturl()

    def _boyutu_ogren(self) -> int:
        istek = urllib.request.Request(self._url, headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(istek, timeout=60) as yanit:
            aralik = yanit.headers.get("Content-Range", "")   # "bytes 0-0/13264172619"
        if "/" not in aralik:
            raise IndirmeHatasi("Sunucu Range isteğini desteklemiyor.")
        return int(aralik.split("/")[-1])

    def _getir(self, bas: int, son: int) -> bytes:
        for deneme in range(5):
            istek = urllib.request.Request(self._url, headers={"Range": f"bytes={bas}-{son}"})
            try:
                with urllib.request.urlopen(istek, timeout=120) as yanit:
                    self.istek_sayisi += 1
                    return yanit.read()
            except urllib.error.HTTPError as hata:
                if hata.code in (401, 403):            # imzalı adresin süresi doldu
                    log.info("Bağlantı yenileniyor (HTTP %s)", hata.code)
                    self._url = self._yonlendirmeyi_coz()
                else:
                    log.warning("HTTP %s, tekrar deneniyor (%d)", hata.code, deneme + 1)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as hata:
                log.warning("Ağ hatası: %s, tekrar deneniyor (%d)", hata, deneme + 1)
        raise IndirmeHatasi(f"{bas}-{son} aralığı 5 denemede indirilemedi.")

    # --- io.RawIOBase arayüzü ---------------------------------------------
    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._konum

    def seek(self, ofset: int, nereden: int = io.SEEK_SET) -> int:
        if nereden == io.SEEK_SET:
            self._konum = ofset
        elif nereden == io.SEEK_CUR:
            self._konum += ofset
        else:                                   # io.SEEK_END
            self._konum = self.boyut + ofset
        return self._konum

    def read(self, n: int = -1) -> bytes:
        if n is None or n < 0:
            n = self.boyut - self._konum
        if n == 0 or self._konum >= self.boyut:
            return b""
        tampon_son = self._tampon_bas + len(self._tampon)
        if not (self._tampon_bas <= self._konum and self._konum + n <= tampon_son):
            son = min(self._konum + max(n, OKUMA_PARCASI), self.boyut) - 1
            self._tampon = self._getir(self._konum, son)
            self._tampon_bas = self._konum
        i = self._konum - self._tampon_bas
        veri = self._tampon[i:i + n]
        self._konum += len(veri)
        return veri

    def readinto(self, b) -> int:
        veri = self.read(len(b))
        b[:len(veri)] = veri
        return len(veri)


def ulke_zipi_indir(arsiv: zipfile.ZipFile, ulke: str, zip_klasoru: Path) -> Path:
    """Dış arşivdeki RDD2022/<ulke>.zip'i (sıkıştırılmadan saklanmış) diske kopyalar."""
    bilgi = arsiv.getinfo(f"RDD2022/{ulke}.zip")
    hedef = zip_klasoru / f"{ulke}.zip"
    if hedef.exists() and hedef.stat().st_size == bilgi.file_size:
        log.info("%s.zip zaten var, atlandı", ulke)
        return hedef
    zip_klasoru.mkdir(parents=True, exist_ok=True)
    log.info("%s.zip indiriliyor (%.0f MB)", ulke, bilgi.file_size / 1e6)
    inen = 0
    with arsiv.open(bilgi) as kaynak, open(hedef, "wb") as cikti:
        while parca := kaynak.read(OKUMA_PARCASI):
            cikti.write(parca)
            inen += len(parca)
            if inen % (OKUMA_PARCASI * 16) < OKUMA_PARCASI:     # ~128 MB'da bir
                log.info("  %s  %%%.0f", ulke, 100 * inen / bilgi.file_size)
    return hedef


def train_klasorunu_ac(ulke_zipi: Path, hedef: Path) -> int:
    """Ülke zip'inden yalnız train/ kısmını açar (test/'in etiketi yok).

    Açılan dosya sayısını döner."""
    with zipfile.ZipFile(ulke_zipi) as ic:
        uyelar = [u for u in ic.namelist() if "/train/" in u.replace("\\", "/")]
        ic.extractall(hedef, members=uyelar)
    return len(uyelar)


def indir(ulkeler: list[str], hedef: Path, zip_sakla: bool = False) -> None:
    uzak = UzakDosya(FIGSHARE_URL)
    log.info("Arşiv boyutu: %.1f GB", uzak.boyut / 1e9)
    with zipfile.ZipFile(io.BufferedReader(uzak, buffer_size=1024 * 1024)) as arsiv:
        mevcut = {Path(a).stem for a in arsiv.namelist()}
        for ulke in ulkeler:
            if ulke not in mevcut:
                log.error("'%s' arşivde yok. Seçenekler: %s", ulke, sorted(mevcut))
                continue
            if (hedef / ulke / "train" / "images").is_dir():
                log.info("%s zaten açılmış, atlandı", ulke)
                continue
            ulke_zipi = ulke_zipi_indir(arsiv, ulke, ZIP_KLASORU)
            adet = train_klasorunu_ac(ulke_zipi, hedef)
            log.info("%s: %d dosya açıldı -> %s", ulke, adet, hedef / ulke)
            if not zip_sakla:
                ulke_zipi.unlink()                       # diskte yer açalım


def listele() -> None:
    uzak = UzakDosya(FIGSHARE_URL)
    with zipfile.ZipFile(io.BufferedReader(uzak, buffer_size=1024 * 1024)) as arsiv:
        for z in arsiv.infolist():
            print(f"{z.filename:32s} {z.file_size / 1e6:9.1f} MB")


def main() -> None:
    ayristirici = argparse.ArgumentParser(description="RDD2022'den seçili ülkeleri indir")
    ayristirici.add_argument("--ulkeler", nargs="+", default=ULKELER)
    ayristirici.add_argument("--listele", action="store_true", help="arşiv içeriğini göster")
    ayristirici.add_argument("--hedef", type=Path, default=HAM_KLASOR)
    ayristirici.add_argument("--zip-sakla", action="store_true", help="ülke zip'lerini silme")
    args = ayristirici.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")
    try:
        if args.listele:
            listele()
        else:
            indir(args.ulkeler, args.hedef, args.zip_sakla)
    except IndirmeHatasi as hata:
        log.error("İndirme başarısız: %s", hata)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
