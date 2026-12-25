FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/data \
    WEB_OUTPUT_DIR=/data/web_output \
    TRANSCRIBER_PROVIDER=sarvam \
    LLM_PROVIDER=heuristic

WORKDIR /app

# `upgrade` takes Debian security fixes that the base image does not have yet.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        curl \
        ffmpeg \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-web.txt requirements-local.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements-local.txt gunicorn -c constraints.txt

COPY . .

RUN mkdir -p /data/web_output \
    && useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app /data

USER appuser

EXPOSE 7860

CMD ["gunicorn", "-c", "gunicorn.conf.py", "wsgi:app"]
