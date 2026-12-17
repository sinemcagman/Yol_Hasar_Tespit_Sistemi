"""Onarım önceliklendirme raporu.

Veritabanındaki raporlar konuma göre gruplanır (aynı çukur farklı fotoğraflarda
tekrar raporlanmış olabilir), her grup için bir öncelik puanı hesaplanır ve liste
en acil olandan başlayarak sıralanır. Sonuç web panelinde tablo, CSV veya PDF
(tarayıcıdan yazdırma) olarak sunulur.

Girdi olarak ``yolhasar.storage.database.rapor_getir`` çıktısının biçimi kullanılır::

    {"rapor": {"id", "goruntu", "enlem", "boylam", "olusturma_tarihi", ...},
     "tespitler": [{"tur", "puan", "siddet", ...}, ...]}
"""

from __future__ import annotations

import csv
import io
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from yolhasar.models import HasarTuru, Konum, Siddet

VARSAYILAN_BIRLESTIRME_M = 25.0
EK_TESPIT_KATSAYISI = 0.05  # her ek tespit puanı %5 artırır
EK_TESPIT_TAVANI = 0.25  # ... ama en fazla %25

ONCELIK_SEVIYELERI = [  # (alt sınır, kod, önerilen süre)
    (75.0, "acil", "24 saat"),
    (50.0, "yuksek", "1 hafta"),
    (25.0, "orta", "1 ay"),
    (0.0, "dusuk", "Planlı bakım"),
]
ONCELIK_ADLARI = {"acil": "Acil", "yuksek": "Yüksek", "orta": "Orta", "dusuk": "Düşük"}


def oncelik_puani(tespit_puanlari: list[float]) -> float:
    """Bir bölgenin 0-100 öncelik puanı.

    ``en_yüksek_puan × (1 + min(0.25, 0.05 × (tespit_sayısı − 1)))``

    Öncelik en tehlikeli hasara göre belirlenir; aynı yerde birden çok hasar olması
    puanı sınırlı ölçüde artırır (çok sayıda küçük çatlak tek bir büyük çukuru geçmesin).
    """
    if not tespit_puanlari:
        return 0.0
    artis = min(EK_TESPIT_TAVANI, EK_TESPIT_KATSAYISI * (len(tespit_puanlari) - 1))
    return round(min(100.0, max(tespit_puanlari) * (1 + artis)), 2)


def oncelik_seviyesi(puan: float) -> tuple[str, str]:
    """Puana karşılık (seviye kodu, önerilen onarım süresi)."""
    for alt, kod, sure in ONCELIK_SEVIYELERI:
        if puan >= alt:
            return kod, sure
    return ONCELIK_SEVIYELERI[-1][1:]


@dataclass
class OncelikSatiri:
    sira: int
    rapor_idleri: list[int]
    konum: Konum | None
    tespit_sayisi: int
    baskin_tur: str | None
    tur_sayilari: dict[str, int]
    en_yuksek_puan: float | None
    en_yuksek_siddet: str | None
    oncelik_puani: float
    oncelik: str
    onerilen_sure: str
    son_tarih: str | None
    dosyalar: list[str] = field(default_factory=list)

    @property
    def rapor_sayisi(self) -> int:
        return len(self.rapor_idleri)

    def sozluk(self) -> dict:
        d = asdict(self)
        d["konum"] = asdict(self.konum) if self.konum else None
        d["rapor_sayisi"] = self.rapor_sayisi
        return d


def _konum(rapor: dict) -> Konum | None:
    if rapor.get("enlem") is None or rapor.get("boylam") is None:
        return None
    return Konum(rapor["enlem"], rapor["boylam"])


def konuma_gore_grupla(kayitlar: list[dict], esik_m: float) -> list[list[dict]]:
    """Birbirine ``esik_m`` metreden yakın raporları aynı gruba koyar.

    Tek bağlantılı kümeleme: A–B ve B–C yakınsa üçü aynı grupta olur. Konumu
    olmayan raporlar ve ``esik_m <= 0`` durumunda her rapor kendi grubundadır.
    Rapor sayısı yüzlerle sınırlı olduğu için O(n²) yeterlidir.
    """
    n = len(kayitlar)
    ebeveyn = list(range(n))

    def kok(i: int) -> int:
        while ebeveyn[i] != i:
            ebeveyn[i] = ebeveyn[ebeveyn[i]]
            i = ebeveyn[i]
        return i

    konumlar = [_konum(k["rapor"]) for k in kayitlar]
    if esik_m > 0:
        for i in range(n):
            if konumlar[i] is None:
                continue
            for j in range(i + 1, n):
                if konumlar[j] is not None and konumlar[i].mesafe_m(konumlar[j]) <= esik_m:
                    ebeveyn[kok(i)] = kok(j)

    gruplar: dict[int, list[dict]] = {}
    for i, kayit in enumerate(kayitlar):
        gruplar.setdefault(kok(i), []).append(kayit)
    return list(gruplar.values())


def _merkez(konumlar: list[Konum]) -> Konum | None:
    if not konumlar:
        return None
    return Konum(
        round(sum(k.enlem for k in konumlar) / len(konumlar), 6),
        round(sum(k.boylam for k in konumlar) / len(konumlar), 6),
    )


def _iso(tarih: str | None) -> str | None:
    return tarih.replace(" ", "T") if tarih else None


def _grup_satiri(grup: list[dict]) -> OncelikSatiri:
    grup = sorted(grup, key=lambda k: k["rapor"]["id"])
    tespitler = [t for k in grup for t in k["tespitler"]]
    puanlar = [float(t["puan"]) for t in tespitler]
    sayilar = Counter(t["tur"] for t in tespitler)
    # Baskın tür: en çok görülen; eşitlikte daha riskli olan (çukur > timsah sırtı > ...)
    baskin = (
        max(sayilar, key=lambda kod: (sayilar[kod], HasarTuru(kod).risk_agirligi))
        if sayilar
        else None
    )
    siddet = (
        max((Siddet(t["siddet"]) for t in tespitler), key=lambda s: s.derece).value
        if tespitler
        else None
    )
    puan = oncelik_puani(puanlar)
    seviye, sure = oncelik_seviyesi(puan)
    tarihler = [t for k in grup if (t := k["rapor"].get("olusturma_tarihi"))]
    return OncelikSatiri(
        sira=0,
        rapor_idleri=[k["rapor"]["id"] for k in grup],
        konum=_merkez([c for c in (_konum(k["rapor"]) for k in grup) if c]),
        tespit_sayisi=len(tespitler),
        baskin_tur=baskin,
        tur_sayilari=dict(sayilar.most_common()),
        en_yuksek_puan=round(max(puanlar), 2) if puanlar else None,
        en_yuksek_siddet=siddet,
        oncelik_puani=puan,
        oncelik=seviye,
        onerilen_sure=sure,
        son_tarih=_iso(max(tarihler)) if tarihler else None,
        dosyalar=[Path(k["rapor"].get("goruntu") or "").name for k in grup],
    )


def oncelik_listesi(
    kayitlar: Iterable[dict],
    birlestirme_m: float = VARSAYILAN_BIRLESTIRME_M,
    hasarsizlari_dahil_et: bool = False,
) -> list[OncelikSatiri]:
    """Kayıtlardan sıralı onarım öncelik listesi üretir.

    Sıralama: öncelik puanı ↓, tespit sayısı ↓, en yeni tarih ↓.
    Hasar içermeyen gruplar varsayılan olarak listeye alınmaz.
    """
    kayitlar = [k for k in kayitlar if k is not None]
    satirlar = [_grup_satiri(g) for g in konuma_gore_grupla(kayitlar, birlestirme_m)]
    if not hasarsizlari_dahil_et:
        satirlar = [s for s in satirlar if s.tespit_sayisi > 0]
    satirlar.sort(key=lambda s: s.son_tarih or "", reverse=True)
    satirlar.sort(key=lambda s: (s.oncelik_puani, s.tespit_sayisi), reverse=True)
    for i, s in enumerate(satirlar, 1):
        s.sira = i
    return satirlar


CSV_BASLIKLARI = [
    "Sıra", "Öncelik", "Öncelik puanı", "Önerilen süre", "Enlem", "Boylam",
    "Rapor sayısı", "Tespit sayısı", "Baskın hasar", "En yüksek şiddet",
    "En yüksek puan", "Hasar dağılımı", "Son rapor", "Rapor ID'leri",
]


def csv_metni(satirlar: list[OncelikSatiri]) -> str:
    """Excel'in Türkçe ayarlarıyla doğrudan açılan CSV.

    UTF-8 BOM (Türkçe karakterler için), ``;`` ayraç ve ``,`` ondalık işareti kullanır.
    """

    def ondalik(x: float | None, basamak: int = 2) -> str:
        return "" if x is None else f"{x:.{basamak}f}".replace(".", ",")

    tampon = io.StringIO()
    yazici = csv.writer(tampon, delimiter=";", lineterminator="\r\n")
    yazici.writerow(CSV_BASLIKLARI)
    for s in satirlar:
        dagilim = ", ".join(f"{HasarTuru(k).ad} ×{n}" for k, n in s.tur_sayilari.items())
        yazici.writerow([
            s.sira,
            ONCELIK_ADLARI[s.oncelik],
            ondalik(s.oncelik_puani),
            s.onerilen_sure,
            ondalik(s.konum.enlem, 6) if s.konum else "",
            ondalik(s.konum.boylam, 6) if s.konum else "",
            s.rapor_sayisi,
            s.tespit_sayisi,
            HasarTuru(s.baskin_tur).ad if s.baskin_tur else "",
            {"dusuk": "Düşük", "orta": "Orta", "yuksek": "Yüksek", "kritik": "Kritik"}.get(
                s.en_yuksek_siddet or "", ""
            ),
            ondalik(s.en_yuksek_puan),
            dagilim,
            (s.son_tarih or "").replace("T", " "),
            " ".join(str(i) for i in s.rapor_idleri),
        ])
    return "\ufeff" + tampon.getvalue()


def csv_yaz(satirlar: list[OncelikSatiri], hedef: str | Path) -> Path:
    hedef = Path(hedef)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(csv_metni(satirlar), encoding="utf-8", newline="")
    return hedef
