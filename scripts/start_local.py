"""Inicia H2Optima en Windows y abre el navegador cuando Django responde."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


def wait_until_ready(url: str, process: subprocess.Popen[bytes], seconds: int = 30) -> bool:
    """Espera la respuesta HTTP sin utilizar el proxy configurado en Windows."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with opener.open(url, timeout=1) as response:
                if response.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            time.sleep(0.5)
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    project_root = Path(__file__).resolve().parent.parent
    manage_py = project_root / "backend" / "manage.py"
    address = f"[::1]:{args.port}"
    base_url = f"http://[::1]:{args.port}"
    access_url = f"{base_url}/cuenta/acceso/"
    health_url = f"{base_url}/api/v1/health/"

    # Se establece solo para este proceso. Evita depender del IPv4 local cuando
    # Windows tiene una regla o filtro que bloquea 127.0.0.1.
    os.environ["DJANGO_ALLOWED_HOSTS"] = "localhost,127.0.0.1,[::1]"

    print("Preparando la base de datos...", flush=True)
    migration = subprocess.run(
        [sys.executable, str(manage_py), "migrate", "--noinput", "--no-color"],
        cwd=project_root,
        check=False,
    )
    if migration.returncode != 0:
        print("ERROR: no fue posible aplicar las migraciones.", flush=True)
        return migration.returncode

    print(f"Iniciando H2Optima en {access_url}", flush=True)
    server = subprocess.Popen(
        [
            sys.executable,
            "-u",
            str(manage_py),
            "runserver",
            address,
            "--ipv6",
            "--noreload",
            "--no-color",
        ],
        cwd=project_root,
    )

    try:
        if not wait_until_ready(health_url, server):
            if server.poll() is None:
                print("ERROR: Django inicio, pero no respondio en 30 segundos.", flush=True)
                server.terminate()
            return server.wait()

        print("H2Optima esta listo. No cierres esta ventana.", flush=True)
        print("Para detenerlo presiona Ctrl+C.", flush=True)
        if not args.no_browser:
            webbrowser.open(access_url)
        return server.wait()
    except KeyboardInterrupt:
        print("\nDeteniendo H2Optima...", flush=True)
        if server.poll() is None:
            server.terminate()
        return server.wait()


if __name__ == "__main__":
    raise SystemExit(main())
