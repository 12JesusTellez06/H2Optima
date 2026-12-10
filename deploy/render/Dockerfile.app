# H2Optima en Render · contenedor de la aplicación
# (web + ms-usuarios + ms-zonas + ms-pronosticos + ms-notificaciones + nginx).
# ms-ia se publica aparte con Dockerfile.ia. Ver render.yaml en la raíz.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=America/Mexico_City \
    TIME_ZONE=America/Mexico_City \
    H2O_APP_DIR=/app \
    H2O_DATA_DIR=/app/data

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY deploy/render/requirements-app.txt /app/deploy/requirements-app.txt
RUN pip install -r /app/deploy/requirements-app.txt

COPY services/web /app/web
COPY services/ms-usuarios /app/ms-usuarios
COPY services/ms-zonas /app/ms-zonas
COPY services/ms-pronosticos /app/ms-pronosticos
COPY services/ms-notificaciones /app/ms-notificaciones
COPY deploy/render/run_all.py deploy/render/nginx.conf.template deploy/render/iniciando.html /app/deploy/

# Las bases (migraciones y las 10 colonias) quedan listas dentro de la imagen,
# así el servicio arranca rápido cada vez que Render lo despierta.
RUN python /app/deploy/run_all.py --prepare

EXPOSE 10000
CMD ["python", "/app/deploy/run_all.py"]
