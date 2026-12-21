# Yol Hasar Tespit Sistemi: FastAPI + web paneli + YOLOv8 (CPU)
#
#   docker build -t yolhasar .
#   docker run -p 8000:8000 -v yolhasar-veri:/veri yolhasar
#
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/uygulama/src \
    YOLHASAR_VERI=/veri \
    YOLO_CONFIG_DIR=/tmp/ultralytics

# OpenCV'nin çalışma zamanı kütüphaneleri
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /uygulama

# PyTorch'un CPU sürümü (CUDA'lı sürüm imajı ~5 GB büyütür). Bağımlılıklar kaynak
# koddan önce kurulur; kod değişince bu katmanlar önbellekten gelir.
RUN pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt ./
RUN pip install -r requirements.txt "ultralytics>=8.3"

# Paket kurulmaz, PYTHONPATH ile çalışır: yolhasar proje kökünü kendi konumundan
# bulur (web/ ve yapay_zeka/modeller/ yolları buna bağlı).
COPY src ./src
COPY web ./web
COPY yapay_zeka/modeller ./yapay_zeka/modeller

RUN useradd --create-home --uid 1000 yolhasar \
    && mkdir -p /veri \
    && chown yolhasar /veri
USER yolhasar
VOLUME ["/veri"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/saglik', timeout=4)"

CMD ["uvicorn", "yolhasar.api.uygulama:uygulama_olustur", "--factory", \
     "--host", "0.0.0.0", "--port", "8000"]
