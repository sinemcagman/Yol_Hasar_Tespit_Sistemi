"""Eğitilmiş YOLOv8 modeliyle çıkarım ve projenin ortak veri modeline dönüşüm.

Model ``yapay_zeka/`` klasöründe eğitildi (bkz. ``yapay_zeka/OKU_BENI.md``). Bu modül
tahminleri ``yolhasar.models.Rapor`` nesnesine çevirir; böylece YOLO sonuçları projenin
şiddet puanlamasından geçer, veritabanına yazılır ve web panelinde gösterilir.

``ultralytics`` isteğe bağlı bir bağımlılıktır (``pip install -e .[ml]``); yalnızca bir
``YoloTespitci`` oluşturulduğunda içe aktarılır.
"""

from __future__ import annotations

import importlib.util
import os
import time
from pathlib import Path

import cv2
import numpy as np

from yolhasar.models import HasarTuru, Kutu, Rapor

PROJE_KOKU = Path(__file__).resolve().parents[3]
VARSAYILAN_MODEL = PROJE_KOKU / "yapay_zeka" / "modeller" / "yolov8s_rdd2_best.pt"
MODEL_ORTAM_DEGISKENI = "YOLHASAR_MODEL"
KARANLIK_ESIGI = 90  # ortalama parlaklık bunun altındaysa CLAHE uygulanır

# Uyarlamalı çıkarım boyutu: (uzun kenar üst sınırı, imgsz). Model 640 px ile eğitildi.
# 4000 px'lik geniş açı görüntülerde 640'a küçültmek ince çatlakları yok eder;
# küçük görüntüleri büyütmek ise sahte doku üretip başarıyı düşürür.
UYARLAMALI_BOYUTLAR = [(1000, 640), (2400, 960)]
EN_BUYUK_IMGSZ = 1280


def uyarlamali_imgsz(genislik: int, yukseklik: int) -> int:
    """Görüntünün uzun kenarına göre çıkarım boyutu: ≤1000 → 640, ≤2400 → 960, üstü → 1280."""
    uzun = max(genislik, yukseklik)
    for sinir, boyut in UYARLAMALI_BOYUTLAR:
        if uzun <= sinir:
            return boyut
    return EN_BUYUK_IMGSZ


def model_yolu() -> Path:
    """Kullanılacak model dosyası: ``YOLHASAR_MODEL`` ortam değişkeni ya da varsayılan model."""
    return Path(os.environ.get(MODEL_ORTAM_DEGISKENI) or VARSAYILAN_MODEL)


def yolo_kullanilabilir() -> bool:
    """``ultralytics`` kurulu ve model dosyası mevcutsa ``True``."""
    return importlib.util.find_spec("ultralytics") is not None and model_yolu().is_file()


def karanlikta_kontrast_ac(goruntu: np.ndarray) -> np.ndarray:
    """Karanlık/gölgeli görüntülerde yalnız parlaklık kanalına CLAHE uygular.

    Eğitimde kullanılan ``yapay_zeka/goruntu_isleme.on_isle(mod="otomatik")`` ile
    aynı davranış: aydınlık görüntüler olduğu gibi modele verilir.
    """
    if cv2.cvtColor(goruntu, cv2.COLOR_BGR2GRAY).mean() >= KARANLIK_ESIGI:
        return goruntu
    lab = cv2.cvtColor(goruntu, cv2.COLOR_BGR2LAB)
    parlaklik, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return cv2.cvtColor(cv2.merge((clahe.apply(parlaklik), a, b)), cv2.COLOR_LAB2BGR)


class YoloTespitci:
    """YOLOv8 hasar tespitçisi.

    >>> tespitci = YoloTespitci()                  # doctest: +SKIP
    >>> rapor = tespitci.tespit(goruntu, "yol.jpg")  # doctest: +SKIP
    >>> rapor.tespitler[0].tur, rapor.tespitler[0].siddet  # doctest: +SKIP
    (<HasarTuru.CUKUR: 'D40'>, <Siddet.YUKSEK: 'yuksek'>)

    ``model`` parametresi testlerde sahte bir model vermek içindir; verilirse
    ``ultralytics`` hiç içe aktarılmaz.
    """

    def __init__(
        self,
        model_dosyasi: str | Path | None = None,
        guven_esigi: float = 0.30,
        imgsz: int | str = "oto",
        tta: bool = True,
        kontrast_ac: bool = True,
        model=None,
    ) -> None:
        if not 0.0 < guven_esigi < 1.0:
            raise ValueError(f"güven eşiği 0 ile 1 arasında olmalı: {guven_esigi}")
        self.guven_esigi = guven_esigi
        if imgsz != "oto" and not (isinstance(imgsz, int) and imgsz > 0 and imgsz % 32 == 0):
            raise ValueError(f"imgsz 'oto' ya da 32'nin pozitif katı olmalı: {imgsz}")
        self.imgsz = imgsz
        self.tta = tta
        self.kontrast_ac = kontrast_ac
        self.model_dosyasi = Path(model_dosyasi) if model_dosyasi else model_yolu()
        if model is None:
            if not self.model_dosyasi.is_file():
                raise FileNotFoundError(f"model dosyası bulunamadı: {self.model_dosyasi}")
            from ultralytics import YOLO

            model = YOLO(str(self.model_dosyasi))
        self._model = model
        self._siniflar = self._sinif_eslemesi(getattr(model, "names", None))
        self.son_sure_ms: float | None = None

    @staticmethod
    def _sinif_eslemesi(adlar) -> dict[int, HasarTuru]:
        """Model sınıf indeksi → ``HasarTuru``.

        Model kendi sınıf adlarını (``{0: 'D00', ...}``) taşıyorsa onlara göre eşlenir;
        böylece farklı sırayla eğitilmiş bir model de doğru çalışır. Ad yoksa
        RDD2022 sırası (D00, D10, D20, D40) varsayılır.
        """
        if isinstance(adlar, (list, tuple)):
            adlar = dict(enumerate(adlar))
        if isinstance(adlar, dict) and adlar:
            return {int(i): HasarTuru.koddan(ad) for i, ad in adlar.items()}
        return {t.sinif_indeksi: t for t in HasarTuru}

    @property
    def model_adi(self) -> str:
        return self.model_dosyasi.name

    def tespit(self, goruntu: np.ndarray, goruntu_adi: str = "") -> Rapor:
        """BGR görüntüdeki hasarları tespit edip puana göre sıralı ``Rapor`` döner."""
        if goruntu is None or goruntu.ndim != 3 or goruntu.shape[2] != 3:
            raise ValueError("YOLO tespiti BGR renkli görüntü bekler")
        yukseklik, genislik = goruntu.shape[:2]
        girdi = karanlikta_kontrast_ac(goruntu) if self.kontrast_ac else goruntu

        baslangic = time.perf_counter()
        imgsz = uyarlamali_imgsz(genislik, yukseklik) if self.imgsz == "oto" else self.imgsz
        sonuc = self._model.predict(girdi, conf=self.guven_esigi, imgsz=imgsz,
                                    augment=self.tta, verbose=False)[0]
        self.son_sure_ms = (time.perf_counter() - baslangic) * 1000

        rapor = Rapor(goruntu_adi, genislik, yukseklik, yontem="yolo", model=self.model_adi)
        kutular = sonuc.boxes
        for xyxy, guven, sinif in zip(_liste(kutular.xyxy), _liste(kutular.conf),
                                      _liste(kutular.cls), strict=True):
            x1, y1, x2, y2 = (float(v) for v in xyxy)
            x1, x2 = max(0.0, x1), min(float(genislik), x2)
            y1, y2 = max(0.0, y1), min(float(yukseklik), y2)
            tur = self._siniflar.get(int(sinif))
            if tur is None or x2 - x1 < 1 or y2 - y1 < 1:
                continue
            rapor.ekle(tur, Kutu.koselerden(x1, y1, x2, y2), round(float(guven), 4))
        rapor.puana_gore_sirala()
        return rapor


def _liste(deger) -> list:
    """torch tensörü, numpy dizisi ya da liste → Python listesi."""
    if hasattr(deger, "tolist"):
        return deger.tolist()
    return list(deger)
