from django.contrib import admin
from django.urls import include, path

from common.salud import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", health),
    path("api/", include("apps.riesgo.urls")),
    path("api/", include("apps.territorio.urls")),
    path("api/", include("apps.copiloto.urls")),
]
