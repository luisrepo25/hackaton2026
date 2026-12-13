from django.urls import path

from apps.riesgo import views

urlpatterns = [
    path("riesgo", views.mapa_riesgo),
    path("riesgo/fechas", views.fechas_riesgo),
    path("municipios/<int:municipio_id>/riesgo", views.detalle_municipio),
]
