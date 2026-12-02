FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HUTCAM_DATA_DIR=/data \
    HUTCAM_FFMPEG=/usr/bin/ffmpeg \
    HUTCAM_BROWSER=/usr/bin/chromium

# Debian supplies native ARM64 binaries on the Jetson and x86-64 binaries on PCs.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates chromium ffmpeg fonts-dejavu-core fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 doktor \
    && useradd --system --uid 10001 --gid doktor --create-home doktor \
    && install -d -o doktor -g doktor -m 0700 /data

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --only-binary=:all: -r requirements.txt

COPY hutcam/ ./hutcam/
COPY models/ ./models/
# The repository includes the production frontend. No Node installation is needed.
COPY static/ ./static/
RUN test -s static/index.html \
    && python -c "from hutcam.doctor import DoctorOverlay; DoctorOverlay().configure(True)"

USER doktor
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "hutcam.app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
