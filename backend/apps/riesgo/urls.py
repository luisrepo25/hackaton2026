from django.urls import path

from apps.riesgo import views

urlpatterns = [
    path("riesgo", views.mapa_riesgo),
    path("riesgo/fechas", views.fechas_riesgo),
    path("pronostico/ultimo", views.pronostico_ultimo),
    path("municipios/<int:municipio_id>/riesgo", views.detalle_municipio),
    path("municipios/<int:municipio_id>/audio", views.audio_municipio),
]
