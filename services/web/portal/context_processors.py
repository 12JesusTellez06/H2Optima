import hashlib

from django.conf import settings

from .slots import other_account_url


def _asset_version():
    """Huella de los CSS/JS: cambia en cuanto cambia cualquier archivo.

    Se agrega como ?v=... a las URLs para que el navegador nunca use una
    versión vieja guardada en caché después de reconstruir H2Optima.
    """
    digest = hashlib.sha1()
    for folder in settings.STATICFILES_DIRS:
        for pattern in ("css/*.css", "js/*.js"):
            for path in sorted(folder.glob(pattern)):
                digest.update(path.name.encode())
                digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


ASSET_VERSION = _asset_version()


def current_user(request):
    user = getattr(request, "h2o_user", None) or request.session.get("usuario") or {}
    return {"current_user": user}


def assets(request):
    return {"asset_v": ASSET_VERSION}


def account_slots(request):
    """Prefijo de la pestaña (/c/N) y liga para abrir otra cuenta a la vez."""
    return {
        "h2o_base": getattr(request, "h2o_base", ""),
        "other_account_url": other_account_url(request),
    }
