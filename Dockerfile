# App image: the Flask server for the Client API (and later the faculty API).
FROM python:3.12-slim

# Keep Python output unbuffered so logs show up in `docker compose logs`,
# and give matplotlib a writable config folder (the server draws result charts).
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app

# Install dependencies first so Docker can cache this layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code.
COPY . .

# Do not run as root inside the container.
RUN useradd --create-home appuser
USER appuser

# PORT lets cloud hosts choose the port; it defaults to 5000 locally.
ENV PORT=5000
EXPOSE 5000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/v1/health' % os.environ.get('PORT','5000'))"

# gunicorn is a production-grade server; `python server.py` is only for quick local tests.
CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT} --workers 2 --access-logfile - server:app"]
