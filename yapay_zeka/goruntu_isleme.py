"""Görüntü işleme yardımcıları (OpenCV + Pillow).

- on_isle()        : karanlık/gölgeli yol fotoğraflarında kontrastı açar (CLAHE), gürültüyü azaltır
- kutulari_ciz()   : tespitleri Türkçe etiketlerle görüntüye çizer
- hasar_puani()    : tespitlerden 0-100 arası yol hasar puanı ve seviye üretir
- video_kareleri() : videodan her n. kareyi verir (yol kamerası kayıtları için)
"""
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np
from ayarlar import SINIF_ADLARI, SINIF_AGIRLIK, SINIF_RENK
from PIL import Image, ImageDraw, ImageFont

_FONT_ADAYLARI = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf",
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def goruntu_oku(yol: str | Path) -> np.ndarray:
    """Türkçe karakterli yollarda da çalışır (cv2.imread 'ş', 'ğ' içeren yolu açamaz)."""
    veri = np.fromfile(str(yol), dtype=np.uint8)
    img = cv2.imdecode(veri, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Görüntü okunamadı: {yol}")
    return img


def goruntu_yaz(yol: str | Path, img: np.ndarray) -> None:
    uzanti = Path(yol).suffix or ".jpg"
    basarili, kodlanmis = cv2.imencode(uzanti, img)
    if not basarili:
        raise ValueError(f"Görüntü kodlanamadı: {yol}")
    kodlanmis.tofile(str(yol))


# --- Ön işleme --------------------------------------------------------------
def kontrast_iyilestir(img: np.ndarray, sinir: float = 2.0, izgara: int = 8) -> np.ndarray:
    """CLAHE: görüntüyü küçük karelere bölüp her birinde histogramı eşitler.
    Sadece parlaklık (L) kanalına uygulanır -> renkler bozulmaz."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    parlaklik_kanali, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=sinir, tileGridSize=(izgara, izgara))
    return cv2.cvtColor(cv2.merge((clahe.apply(parlaklik_kanali), a, b)), cv2.COLOR_LAB2BGR)


def gurultu_azalt(img: np.ndarray) -> np.ndarray:
    """Bilateral filtre: gürültüyü siler ama kenarları (çatlakları) korur."""
    return cv2.bilateralFilter(img, d=7, sigmaColor=50, sigmaSpace=50)


def parlaklik(img: np.ndarray) -> float:
    return float(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).mean())


def on_isle(img: np.ndarray, mod: str = "otomatik") -> np.ndarray:
    """mod: 'yok' | 'clahe' | 'tam' | 'otomatik' (karanlıksa CLAHE uygular)."""
    if mod == "yok":
        return img
    if mod == "clahe":
        return kontrast_iyilestir(img)
    if mod == "tam":
        return kontrast_iyilestir(gurultu_azalt(img))
    if mod == "otomatik":
        return kontrast_iyilestir(img) if parlaklik(img) < 90 else img
    raise ValueError(f"Bilinmeyen ön işleme modu: {mod}")


# --- Çizim --------------------------------------------------------------------
def _font(boyut: int) -> ImageFont.ImageFont:
    for aday in _FONT_ADAYLARI:
        if Path(aday).exists():
            return ImageFont.truetype(aday, boyut)
    return ImageFont.load_default()


def kutulari_ciz(img: np.ndarray, tespitler: list[dict]) -> np.ndarray:
    """tespitler: [{'sinif': 'D40', 'guven': 0.87, 'kutu': [x1, y1, x2, y2]}, ...]
    cv2.putText Türkçe harf (ç, ş, ı) yazamadığı için yazıyı Pillow ile basıyoruz."""
    cikti = img.copy()
    kalinlik = max(2, round(min(img.shape[:2]) / 300))
    for t in tespitler:
        x1, y1, x2, y2 = map(int, t["kutu"])
        cv2.rectangle(cikti, (x1, y1), (x2, y2), SINIF_RENK[t["sinif"]], kalinlik)

    pil = Image.fromarray(cv2.cvtColor(cikti, cv2.COLOR_BGR2RGB))
    ciz = ImageDraw.Draw(pil)
    font = _font(max(14, round(min(img.shape[:2]) / 40)))
    for t in tespitler:
        x1, y1 = int(t["kutu"][0]), int(t["kutu"][1])
        yazi = f"{SINIF_ADLARI[t['sinif']]} {t['guven']:.2f}"
        sol, ust, sag, alt = ciz.textbbox((0, 0), yazi, font=font)
        y_yazi = max(0, y1 - (alt - ust) - 6)
        b, g, r = SINIF_RENK[t["sinif"]]
        ciz.rectangle([x1, y_yazi, x1 + sag - sol + 8, y_yazi + alt - ust + 6], fill=(r, g, b))
        ciz.text((x1 + 4, y_yazi + 3 - ust), yazi, font=font, fill=(255, 255, 255))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


# --- Hasar puanı ----------------------------------------------------------------
def hasar_puani(tespitler: list[dict], genislik: int, yukseklik: int) -> dict:
    """Basit, açıklanabilir bir puan (0-100):
    her tespit için  sınıf_ağırlığı x güven x sqrt(kutu_alanı / görüntü_alanı)  toplanır.
    sqrt: büyük çukur önemli ama alan 4 katına çıkınca puan 4 değil 2 kat artsın."""
    alan = genislik * yukseklik
    ham = sum(SINIF_AGIRLIK[t["sinif"]] * t["guven"]
              * (((t["kutu"][2] - t["kutu"][0]) * (t["kutu"][3] - t["kutu"][1]) / alan) ** 0.5)
              for t in tespitler)
    puan = round(min(100.0, ham * 100), 1)
    if puan == 0:
        seviye = "hasarsız"
    elif puan < 20:
        seviye = "hafif"
    elif puan < 50:
        seviye = "orta"
    else:
        seviye = "ağır"
    sayilar = {s: sum(1 for t in tespitler if t["sinif"] == s) for s in SINIF_ADLARI}
    return {"puan": puan, "seviye": seviye, "sinif_sayilari": sayilar}


# --- Video ----------------------------------------------------------------------
def video_kareleri(yol: str | Path, her_n: int = 10) -> Iterator[tuple[int, np.ndarray]]:
    """Generator: (kare_no, kare). Bellekte tüm videoyu tutmaz."""
    video = cv2.VideoCapture(str(yol))
    if not video.isOpened():
        raise ValueError(f"Video açılamadı: {yol}")
    try:
        kare_no = 0
        while True:
            okundu, kare = video.read()
            if not okundu:
                break
            if kare_no % her_n == 0:
                yield kare_no, kare
            kare_no += 1
    finally:
        video.release()
