from .models import ActivityLog


def get_client_ip(request):
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or None


def log_activity(
    request,
    *,
    action,
    module,
    description,
    successful=True,
    metadata=None,
    user=None,
):
    actor = user or (request.user if request.user.is_authenticated else None)
    return ActivityLog.objects.create(
        user=actor,
        action=action,
        module=module,
        description=description,
        successful=successful,
        metadata=metadata or {},
        ip_address=get_client_ip(request),
    )
