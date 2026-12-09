def current_user(request):
    user = getattr(request, "h2o_user", None) or request.session.get("usuario") or {}
    return {"current_user": user}
