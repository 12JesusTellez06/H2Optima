from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("cuenta/", include("apps.accounts.urls")),
    path("", include("apps.dashboard.urls")),
    path("admin/", admin.site.urls),
    path("api/v1/", include("api.v1.urls")),
]

