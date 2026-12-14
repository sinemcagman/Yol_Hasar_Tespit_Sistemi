"""Projenin tüm sabitleri tek yerde (4. hafta: kurallar.py mantığı).

Başka dosyalar buradan içe aktarır:  from ayarlar import SINIFLAR, VERI_KLASORU
"""
from pathlib import Path

# --- Klasörler -------------------------------------------------------------
PROJE_KLASORU = Path(__file__).resolve().parent
VERI_KLASORU = PROJE_KLASORU / "veri"
ZIP_KLASORU = VERI_KLASORU / "zip"          # indirilen RDD2022 arşivleri
HAM_KLASOR = VERI_KLASORU / "ham"           # arşivlerden çıkan Pascal VOC hâli
YOLO_KLASORU = VERI_KLASORU / "yolo"        # YOLO formatına çevrilmiş hâli
DATA_YAML = YOLO_KLASORU / "data.yaml"
CALISMA_KLASORU = PROJE_KLASORU / "calismalar"  # eğitim çıktıları (runs)

# --- RDD2022 ---------------------------------------------------------------
# Kaynak: https://github.com/sekilab/RoadDamageDetector  (lisans: CC BY-SA 4.0)
RDD_TABAN_URL = ("https://bigdatacup.s3.ap-northeast-1.amazonaws.com/2022/"
                 "CRDDC2022/RDD2022/Country_Specific_Data_CRDDC2022")
ULKELER = ["Czech", "India", "United_States", "Japan"]   # Norway 9.9 GB, alınmadı

# YOLO sınıf sırası ÖNEMLİ: etiket dosyalarındaki 0,1,2,3 bu listeye göre.
SINIFLAR = ["D00", "D10", "D20", "D40"]

SINIF_ADLARI = {
    "D00": "Boyuna çatlak",
    "D10": "Enine çatlak",
    "D20": "Timsah sırtı çatlak",
    "D40": "Çukur",
}

# Hasar ciddiyeti için sınıf ağırlıkları (çukur en tehlikelisi).
SINIF_AGIRLIK = {"D00": 1.0, "D10": 1.0, "D20": 2.0, "D40": 3.0}

# Renkler OpenCV'de BGR sırasıyla.
SINIF_RENK = {
    "D00": (255, 170, 0),
    "D10": (0, 200, 255),
    "D20": (200, 0, 255),
    "D40": (0, 0, 255),
}

# --- Eğitim varsayılanları (RTX 3050 4 GB için) ----------------------------
VARSAYILAN_MODEL = "yolov8s.pt"
VARSAYILAN_IMGSZ = 640
VARSAYILAN_BATCH = 8       # ~1.9 GB VRAM. 16 sığıyor ama 2. epoch başında OOM verdi.
VARSAYILAN_EPOCH = 50
DOGRULAMA_ORANI = 0.15      # train'in %15'i doğrulamaya ayrılır
RASTGELE_TOHUM = 42
