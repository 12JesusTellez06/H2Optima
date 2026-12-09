from .models import ActivityLog


def get_client_ip(request):
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def log_activity(
    request,
    *,
    action,
    module,
    description,
    user=None,
    successful=True,
    metadata=None,
    source_service="ms-usuarios",
):
    actor = user
    if actor is None and request.user and request.user.is_authenticated:
        actor = request.user
    return ActivityLog.objects.create(
        user=actor,
        action=action,
        module=module,
        description=description[:255],
        successful=successful,
        metadata=metadata or {},
        ip_address=get_client_ip(request),
        source_service=source_service,
    )
