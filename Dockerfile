# Étape 1 : installation des dépendances
FROM python:3.13-slim AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Étape 2 : image finale
FROM python:3.13-slim
WORKDIR /app

# Correctifs de sécurité des paquets système
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Utilisateur non root
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app

# On ne récupère que le résultat de l'étape build
COPY --from=build /install /usr/local

COPY wsgi.py .
COPY app ./app

ARG APP_VERSION=dev
ENV APP_VERSION=${APP_VERSION} \
    VINCITASKS_DB=/tmp/vincitasks.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["gunicorn", "-b", "0.0.0.0:8000", "wsgi:app"]