"""Маршруты проекта: админка + вход/выход Django + маршруты магазина."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # login/logout по адресам accounts/login, accounts/logout (шаблоны пишем сами)
    path('accounts/', include('django.contrib.auth.urls')),
    path('', include('shop.urls')),
]
