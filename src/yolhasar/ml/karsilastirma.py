"""Tespit yöntemlerini etiketli görüntülerde karşılaştırma (ROADMAP PR 13).

Her yöntemin tahminleri gerçek kutularla IoU ≥ eşik (varsayılan 0.5) olacak şekilde
eşleştirilir; sınıf bazında ve sınıftan bağımsız precision / recall / F1, görüntü
düzeyinde "hasar var mı" doğruluğu ve görüntü başına süre hesaplanır.

Etiketler iki biçimde okunabilir:

- Pascal VOC XML (RDD2022'nin özgün biçimi): ``goruntu.jpg`` + ``goruntu.xml``
- YOLO txt (``yapay_zeka/veri/yolo``): ``images/val/x.jpg`` + ``labels/val/x.txt``
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from yolhasar.models import HasarTuru, Kutu, Rapor

TURLER = list(HasarTuru)


@dataclass(frozen=True)
class GercekKutu:
    tur: HasarTuru
    kutu: Kutu


@dataclass
class Sayac:
    dogru: int = 0  # TP
    yanlis: int = 0  # FP
    kacan: int = 0  # FN

    @property
    def precision(self) -> float:
        return self.dogru / (self.dogru + self.yanlis) if self.dogru + self.yanlis else 0.0

    @property
    def recall(self) -> float:
        return self.dogru / (self.dogru + self.kacan) if self.dogru + self.kacan else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def sozluk(self) -> dict:
        return {
            "tp": self.dogru, "fp": self.yanlis, "fn": self.kacan,
            "precision": round(self.precision, 3),
            "recall": round(self.recall, 3),
            "f1": round(self.f1, 3),
        }


@dataclass
class YontemSonucu:
    yontem: str
    sinif: dict[HasarTuru, Sayac] = field(default_factory=lambda: {t: Sayac() for t in TURLER})
    sinifsiz: Sayac = field(default_factory=Sayac)
    goruntu_dogru: int = 0  # "hasar var/yok" kararı doğru olan görüntü sayısı
    goruntu_sayisi: int = 0
    sureler_ms: list[float] = field(default_factory=list)

    @property
    def genel(self) -> Sayac:
        """Sınıf eşleşmesi gerektiren toplam (mikro ortalama)."""
        toplam = Sayac()
        for s in self.sinif.values():
            toplam.dogru += s.dogru
            toplam.yanlis += s.yanlis
            toplam.kacan += s.kacan
        return toplam

    @property
    def ortalama_ms(self) -> float:
        return sum(self.sureler_ms) / len(self.sureler_ms) if self.sureler_ms else 0.0

    def sozluk(self) -> dict:
        return {
            "yontem": self.yontem,
            "goruntu_sayisi": self.goruntu_sayisi,
            "genel": self.genel.sozluk(),
            "sinif_bagimsiz": self.sinifsiz.sozluk(),
            "sinif_bazinda": {t.value: {"ad": t.ad, **s.sozluk()} for t, s in self.sinif.items()},
            "goruntu_duzeyi_dogruluk": round(
                self.goruntu_dogru / self.goruntu_sayisi if self.goruntu_sayisi else 0.0, 3
            ),
            "ortalama_ms": round(self.ortalama_ms, 1),
        }


# --- Etiket okuma ---------------------------------------------------------------------


def voc_oku(xml_yolu: str | Path) -> list[GercekKutu]:
    """Pascal VOC XML'inden yalnızca projedeki dört sınıfı okur (``Repair`` vb. atlanır)."""
    kok = ET.parse(xml_yolu).getroot()
    sonuc = []
    for nesne in kok.iter("object"):
        ad = (nesne.findtext("name") or "").strip().upper()
        kutu = nesne.find("bndbox")
        if kutu is None or ad not in {t.value for t in TURLER}:
            continue
        x1, y1, x2, y2 = (float(kutu.findtext(k, "0")) for k in ("xmin", "ymin", "xmax", "ymax"))
        if abs(x2 - x1) < 2 or abs(y2 - y1) < 2:
            continue
        sonuc.append(GercekKutu(HasarTuru(ad), Kutu.koselerden(x1, y1, x2, y2)))
    return sonuc


def yolo_txt_oku(txt_yolu: str | Path, genislik: int, yukseklik: int) -> list[GercekKutu]:
    """YOLO etiket dosyası (``sinif cx cy w h``, normalize)."""
    yol = Path(txt_yolu)
    if not yol.exists():
        return []
    sonuc = []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        parca = satir.split()
        if len(parca) != 5:
            continue
        sinif, cx, cy, w, h = int(parca[0]), *map(float, parca[1:])
        if w <= 0 or h <= 0:
            continue
        sonuc.append(GercekKutu(HasarTuru.indeksten(sinif),
                                Kutu.yolodan(cx, cy, w, h, genislik, yukseklik)))
    return sonuc


def _yolo_okuyucu(txt: Path) -> Callable[[int, int], list[GercekKutu]]:
    return lambda genislik, yukseklik: yolo_txt_oku(txt, genislik, yukseklik)


def _voc_okuyucu(xml: Path) -> Callable[[int, int], list[GercekKutu]]:
    return lambda genislik, yukseklik: voc_oku(xml) if xml.exists() else []


def ornekleri_bul(klasor: str | Path) -> list[tuple[Path, Callable[[int, int], list]]]:
    """Klasördeki (görüntü, etiket okuyucu) çiftleri.

    ``klasor`` içinde ``images/val`` varsa YOLO düzeni, yoksa yan yana jpg+xml varsayılır.
    Etiketi olmayan görüntüler hasarsız kabul edilir.
    """
    klasor = Path(klasor)
    yolo_goruntu = klasor / "images" / "val"
    if yolo_goruntu.is_dir():
        etiketler = klasor / "labels" / "val"
        return [
            (g, _yolo_okuyucu(etiketler / f"{g.stem}.txt"))
            for g in sorted(yolo_goruntu.iterdir())
            if g.suffix.lower() in {".jpg", ".jpeg", ".png"}
        ]
    return [(g, _voc_okuyucu(g.with_suffix(".xml"))) for g in sorted(klasor.glob("*.jpg"))]


# --- Eşleştirme ----------------------------------------------------------------------


def eslestir(
    tahminler: list[tuple[HasarTuru, Kutu, float]],
    gercekler: list[GercekKutu],
    iou_esigi: float = 0.5,
    sinif_gerekli: bool = True,
) -> tuple[int, int, int]:
    """Açgözlü eşleştirme: en güvenli tahminden başlayarak en yüksek IoU'lu boş gerçek kutu.

    (TP, FP, FN) döner. mAP hesaplarındaki standart eşleştirme ile aynı mantık.
    """
    kullanildi = [False] * len(gercekler)
    tp = 0
    for tur, kutu, _ in sorted(tahminler, key=lambda t: t[2], reverse=True):
        en_iyi, en_iyi_iou = -1, iou_esigi
        for i, g in enumerate(gercekler):
            if kullanildi[i] or (sinif_gerekli and g.tur is not tur):
                continue
            iou = kutu.iou(g.kutu)
            if iou >= en_iyi_iou:
                en_iyi, en_iyi_iou = i, iou
        if en_iyi >= 0:
            kullanildi[en_iyi] = True
            tp += 1
    return tp, len(tahminler) - tp, len(gercekler) - tp


def rapordan(rapor: Rapor) -> list[tuple[HasarTuru, Kutu, float]]:
    return [(t.tur, t.kutu, t.guven) for t in rapor.tespitler]


def sonuca_ekle(
    sonuc: YontemSonucu,
    tahminler: list[tuple[HasarTuru, Kutu, float]],
    gercekler: list[GercekKutu],
    sure_ms: float,
    iou_esigi: float = 0.5,
) -> None:
    for tur in TURLER:
        tp, fp, fn = eslestir([t for t in tahminler if t[0] is tur],
                              [g for g in gercekler if g.tur is tur], iou_esigi)
        s = sonuc.sinif[tur]
        s.dogru, s.yanlis, s.kacan = s.dogru + tp, s.yanlis + fp, s.kacan + fn
    tp, fp, fn = eslestir(tahminler, gercekler, iou_esigi, sinif_gerekli=False)
    sonuc.sinifsiz.dogru += tp
    sonuc.sinifsiz.yanlis += fp
    sonuc.sinifsiz.kacan += fn
    sonuc.goruntu_sayisi += 1
    sonuc.goruntu_dogru += int(bool(tahminler) == bool(gercekler))
    sonuc.sureler_ms.append(sure_ms)


def markdown_tablo(sonuclar: Iterable[YontemSonucu]) -> str:
    """Sonuçları rapora yapıştırılabilir Markdown tablolarına çevirir."""
    sonuclar = list(sonuclar)
    satirlar = [
        "| Yöntem | Precision | Recall | F1 | Sınıftan bağımsız F1 | Görüntü doğruluğu "
        "| ms/görüntü |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in sonuclar:
        g = s.genel
        satirlar.append(
            f"| {s.yontem} | {g.precision:.3f} | {g.recall:.3f} | {g.f1:.3f} | "
            f"{s.sinifsiz.f1:.3f} | {s.goruntu_dogru / max(1, s.goruntu_sayisi):.3f} | "
            f"{s.ortalama_ms:.1f} |"
        )
    satirlar += ["", "| Sınıf | " + " | ".join(f"{s.yontem} F1" for s in sonuclar) + " |",
                 "|---|" + "---|" * len(sonuclar)]
    for t in TURLER:
        satirlar.append(f"| {t.value} {t.ad} | "
                        + " | ".join(f"{s.sinif[t].f1:.3f}" for s in sonuclar) + " |")
    return "\n".join(satirlar)
