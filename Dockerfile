# Naming Radar web app. Hugging Face Spaces (Docker SDK) builds this file itself; you only need Docker on your
# own computer to test it first. Nothing is stored in the container: each run's file is deleted after an hour.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=7860 \
    NR_CACHE_DIR=/tmp/nr_cache

# Hugging Face runs containers as user 1000
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

COPY --chown=user:user . .
USER user

EXPOSE 7860
# One worker so the progress of background runs stays in one process; threads serve the page and the status polls.
CMD ["gunicorn", "--workers", "1", "--threads", "8", "--timeout", "120", "--bind", "0.0.0.0:7860", "naming_radar.webapp:app"]
