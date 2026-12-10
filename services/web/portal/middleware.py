from django.http import JsonResponse
from django.shortcuts import render

from .api import ServiceUnavailable


class ServiceUnavailableMiddleware:
    """Muestra una página clara (o JSON) cuando un microservicio está caído."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if not isinstance(exception, ServiceUnavailable):
            return None
        if request.path_info.startswith("/portal-api/"):
            return JsonResponse({"detalle": str(exception)}, status=503)
        return render(
            request,
            "errors/service_unavailable.html",
            {"message": str(exception), "service": exception.service},
            status=503,
        )
