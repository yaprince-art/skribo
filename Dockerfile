# SKRIBO — image de production
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    SKRIBO_DATA_DIR=/data \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# ffmpeg : encodage vidéo et audio.
# libgl1 / libglib2.0-0 : dépendances d'OpenCV sur une image Debian minimale.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .

# Les données utilisateur vivent ici : c'est le point de montage du
# disque persistant en production.
RUN mkdir -p /data/projects /data/output /data/assets/uploads \
    /data/assets/generated /data/assets/audio/imports /data/temp

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=4).read()"

# Forme shell pour que ${PORT} fourni par l'hébergeur soit pris en compte.
CMD streamlit run app.py --server.port=${PORT:-8501} --server.address=0.0.0.0
