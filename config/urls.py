"""Rotas do Autorizei: área administrativa em /admin e telas do sistema na raiz."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
]
