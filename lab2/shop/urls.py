"""Маршруты магазина."""
from django.urls import path

from . import views

urlpatterns = [
    path('', views.phone_list, name='phone_list'),
    path('accessories/', views.accessory_list, name='accessory_list'),
    path('cart/', views.cart_detail, name='cart_detail'),
    path('cart/add/<str:kind>/<int:pk>/', views.cart_add, name='cart_add'),
    path('cart/remove/<str:key>/', views.cart_remove, name='cart_remove'),
    path('checkout/', views.checkout, name='checkout'),
    path('purchases/', views.purchase_list, name='purchase_list'),
    path('purchases/<int:pk>/', views.purchase_detail, name='purchase_detail'),
    path('signup/', views.signup, name='signup'),
]
