from django.urls import path

from apps.territorio import views

urlpatterns = [
    path("municipios", views.lista_municipios),
    path("focos", views.focos_fecha),
]
