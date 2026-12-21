"""YOLOv8 modelinin API süreci içinde bir kez, ilk ihtiyaçta yüklenmesi."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

import numpy as np

from yolhasar.models import Rapor

log = logging.getLogger("yolhasar.api")


def _varsayilan_fabrika():
    from yolhasar.ml import YoloTespitci, yolo_kullanilabilir

    if not yolo_kullanilabilir():
        raise RuntimeError("ultralytics kurulu değil ya da model dosyası bulunamadı")
    return YoloTespitci()


class ModelYoneticisi:
    """Modeli tembel yükler; yükleme başarısızsa sebebini ``hata`` alanında tutar.

    Testlerde ``fabrika`` yerine sahte bir tespitçi döndüren fonksiyon verilir.
    """

    def __init__(self, fabrika: Callable[[], object] | None = None):
        self._fabrika = fabrika or _varsayilan_fabrika
        self._model = None
        self._denendi = False
        self._kilit = threading.Lock()
        self.hata: str | None = None

    def model(self):
        with self._kilit:
            if not self._denendi:
                self._denendi = True
                try:
                    self._model = self._fabrika()
                except Exception as hata:  # noqa: BLE001 - sebep sağlık ucunda gösterilir
                    self.hata = str(hata)
                    log.warning("YOLO kullanılamıyor: %s", hata)
            return self._model

    def yontemler(self) -> list[str]:
        return ["yolo"] if self.model() is not None else []

    def tespit(self, goruntu: np.ndarray) -> Rapor | None:
        """Model yoksa ``None`` döner; çağıran 503 verir."""
        model = self.model()
        if model is None:
            return None
        rapor = model.tespit(goruntu)
        rapor.yontem = "yolo"
        rapor.model = getattr(model, "model_adi", rapor.model)
        return rapor
