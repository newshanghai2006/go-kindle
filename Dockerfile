# Debian bookworm still supports linux/arm/v7 as well as arm64 and amd64.
# Distro Pillow avoids compiling Pillow on a small 32-bit ARM board.
FROM debian:bookworm-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pil python3-venv ca-certificates tzdata fonts-wqy-microhei \
    && rm -rf /var/lib/apt/lists/* \
    && python3 -m venv --system-site-packages /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir 'lunar_python>=1.4.8,<2'
WORKDIR /app
COPY dashboard /app/dashboard
COPY font.ttf /app/font.ttf
RUN useradd --system --user-group --uid 10001 dashboard && mkdir /app/data && chown dashboard:dashboard /app/data
USER dashboard
EXPOSE 8092
VOLUME ["/app/data"]
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s CMD /opt/venv/bin/python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8092/healthz', timeout=3)"
ENTRYPOINT ["/opt/venv/bin/python", "-m", "dashboard"]
