"""Arranca H2Optima completo en un solo contenedor (versión publicada en Render).

Docker Compose usa 9 contenedores. En el plan gratuito de Render cada servicio
tiene 512 MB, así que aquí corren juntos, como procesos:

    nginx (puerto $PORT)  ──►  web :8000
                               ms-usuarios :8001
                               ms-zonas :8002
                               ms-pronosticos :8004
                               ms-notificaciones :8005
    ms-ia vive en su propio servicio de Render (IA_URL).

Cada microservicio conserva su propia base (un archivo SQLite por servicio) y
se siguen hablando por HTTP con el token JWT, igual que en Docker Compose.

Uso:
    python run_all.py --prepare   # durante la construcción: migra y carga datos
    python run_all.py             # al iniciar el contenedor
"""

import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

APP = Path(os.environ.get("H2O_APP_DIR", "/app"))
DATA = Path(os.environ.get("H2O_DATA_DIR", APP / "data"))
PORT = os.environ.get("PORT", "10000")
IA_URL = os.environ.get("IA_URL", "").rstrip("/")
WAHA_URL = os.environ.get("WAHA_URL", "").rstrip("/")
SELF_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
# «1-5 07-21» = de lunes (1) a viernes (5), de 7 a 21 h. Vacío = no mantener despierto.
KEEP_AWAKE = os.environ.get("KEEP_AWAKE", "").strip()
PUBLIC_HOST = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")

SERVICES = {
    # nombre: (carpeta, puerto)
    "ms-usuarios": ("ms-usuarios", 8001),
    "ms-zonas": ("ms-zonas", 8002),
    "ms-pronosticos": ("ms-pronosticos", 8004),
    "ms-notificaciones": ("ms-notificaciones", 8005),
    "web": ("web", 8000),
}
DATABASES = ("ms-usuarios", "ms-zonas", "ms-pronosticos", "ms-notificaciones")


def log(message):
    print(f"[h2optima] {message}", flush=True)


def common_env():
    hosts = ["localhost", "127.0.0.1", ".onrender.com"]
    if PUBLIC_HOST:
        hosts.append(PUBLIC_HOST)
    origins = ["https://*.onrender.com"]
    if PUBLIC_HOST:
        origins.append(f"https://{PUBLIC_HOST}")
    env = {
        **os.environ,
        "PYTHONUNBUFFERED": "1",
        "DB_ENGINE": "sqlite",
        "DJANGO_DEBUG": "False",
        "DJANGO_ALLOWED_HOSTS": ",".join(hosts),
        "CSRF_TRUSTED_ORIGINS": ",".join(origins),
        "TIME_ZONE": os.environ.get("TIME_ZONE", "America/Mexico_City"),
        "TZ": os.environ.get("TIME_ZONE", "America/Mexico_City"),
        "USUARIOS_URL": "http://127.0.0.1:8001",
        "ZONAS_URL": "http://127.0.0.1:8002",
        "PRONOSTICOS_URL": "http://127.0.0.1:8004",
        "NOTIFICACIONES_URL": "http://127.0.0.1:8005",
        "IA_URL": IA_URL or "http://127.0.0.1:8003",
        # El servicio de IA gratuito puede tardar ~1 min en despertar.
        "SERVICE_TIMEOUT_SECONDS": os.environ.get("SERVICE_TIMEOUT_SECONDS", "100"),
        # waha = WhatsApp real con el servicio WAHA; simulado = solo se guardan.
        "NOTIF_MODO": os.environ.get("H2O_NOTIF_MODO", "simulado"),
        # WAHA gratuito puede tardar ~1 min en despertar.
        "WAHA_TIMEOUT_SECONDS": os.environ.get("WAHA_TIMEOUT_SECONDS", "60"),
        "BEHIND_HTTPS_PROXY": os.environ.get("BEHIND_HTTPS_PROXY", "true"),
    }
    return env


def service_env(name):
    env = common_env()
    if name in DATABASES:
        env["DB_SQLITE_PATH"] = str(DATA / f"{name}.sqlite3")
    if name == "ms-pronosticos":
        env["SERVICE_TIMEOUT_SECONDS"] = "90"
    return env


def manage(name, *args):
    folder, _port = SERVICES[name]
    command = [sys.executable, "manage.py", *args]
    log(f"{name}: {' '.join(args)}")
    subprocess.run(command, cwd=APP / folder, env=service_env(name), check=True)


def prepare():
    """Migraciones y datos de las colonias (se hace al construir la imagen)."""
    DATA.mkdir(parents=True, exist_ok=True)
    for name in DATABASES:
        manage(name, "migrate", "--noinput")
    manage("ms-zonas", "seed_jiquilpan", "--si-vacio")
    log("Bases preparadas.")


def write_nginx_conf():
    ia = urlparse(IA_URL) if IA_URL else None
    ia_block = ""
    if ia and ia.scheme == "https":
        ia_block = f"""
    location /api/ia/ {{
        proxy_pass {IA_URL};
        proxy_set_header Host {ia.hostname};
        proxy_ssl_server_name on;
        proxy_read_timeout 120s;
    }}"""
    template = (APP / "deploy" / "nginx.conf.template").read_text(encoding="utf-8")
    conf = template.replace("__PORT__", PORT).replace("__IA_BLOCK__", ia_block)
    Path("/etc/nginx/conf.d/default.conf").write_text(conf, encoding="utf-8")
    default_site = Path("/etc/nginx/sites-enabled/default")
    if default_site.exists():
        default_site.unlink()


def in_awake_window(now=None):
    """True dentro de la ventana KEEP_AWAKE (por ejemplo «1-5 07-21»)."""
    if not KEEP_AWAKE:
        return False
    try:
        days, hours = KEEP_AWAKE.split()
        first_day, last_day = (int(part) for part in days.split("-"))
        first_hour, last_hour = (int(part) for part in hours.split("-"))
    except ValueError:
        log(f"KEEP_AWAKE no válido: {KEEP_AWAKE!r} (ejemplo: 1-5 07-21)")
        return False
    now = now or time.localtime()
    weekday = now.tm_wday + 1  # 1 = lunes … 7 = domingo
    return first_day <= weekday <= last_day and first_hour <= now.tm_hour < last_hour


def ping(name, url, timeout=90):
    try:
        urllib.request.urlopen(url, timeout=timeout).read()
        log(f"{name} en línea.")
    except Exception as error:
        log(f"{name} todavía no responde: {error}")


def keep_services_awake():
    """Despierta a la IA y a WAHA, y los mantiene despiertos mientras la app lo esté.

    Dentro de la ventana KEEP_AWAKE la app también se visita a sí misma para que
    Render no la duerma (y así WhatsApp no pierde la vinculación).
    """
    while True:
        if IA_URL:
            ping("IA", f"{IA_URL}/api/ia/health")
        if WAHA_URL:
            ping("WAHA", f"{WAHA_URL}/ping")
        if SELF_URL and in_awake_window():
            ping("Portal", f"{SELF_URL}/gateway/health", timeout=30)
        time.sleep(8 * 60)


def main():
    if "--prepare" in sys.argv:
        prepare()
        return

    DATA.mkdir(parents=True, exist_ok=True)
    if not (DATA / "ms-zonas.sqlite3").exists():
        prepare()
    manage("ms-usuarios", "seed_demo_accounts")

    processes = []
    write_nginx_conf()
    # nginx primero: Render ve el puerto abierto y muestra «Iniciando…» mientras tanto.
    processes.append(("nginx", subprocess.Popen(["nginx", "-g", "daemon off;"])))
    threading.Thread(target=keep_services_awake, daemon=True).start()

    for name, (folder, port) in SERVICES.items():
        # waitress: un solo proceso con hilos (gunicorn duplica la memoria con su
        # proceso maestro y el plan gratuito solo tiene 512 MB).
        command = [
            sys.executable,
            "-m",
            "waitress",
            f"--listen=127.0.0.1:{port}",
            "--threads=4",
            "--channel-timeout=120",
            "config.wsgi:application",
        ]
        processes.append((name, subprocess.Popen(command, cwd=APP / folder, env=service_env(name))))
        log(f"{name} iniciado en el puerto {port}.")

    def stop(*_args, code=0):
        for _name, process in processes:
            if process.poll() is None:
                process.terminate()
        sys.exit(code)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    while True:
        for name, process in processes:
            if process.poll() is not None:
                log(f"{name} se detuvo (código {process.returncode}); reiniciando el contenedor.")
                stop(code=1)
        time.sleep(2)


if __name__ == "__main__":
    main()
