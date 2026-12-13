from django.urls import path

from apps.copiloto import views

urlpatterns = [path("copiloto", views.consultar_copiloto)]
