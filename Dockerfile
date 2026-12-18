FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV HOST=0.0.0.0
ENV PORT=4173
ENV DB_PATH=/data/jitunbd.sqlite3

RUN mkdir -p /data
EXPOSE 4173

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:4173/api/health', timeout=3).read()" || exit 1

CMD ["python3", "server.py"]
