FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV HOST=0.0.0.0
ENV PORT=4173
ENV DB_PATH=/data/jitunbd.sqlite3

RUN mkdir -p /data
EXPOSE 4173

CMD ["python3", "server.py"]
