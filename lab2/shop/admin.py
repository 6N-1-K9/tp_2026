"""Регистрация моделей магазина в административной панели Django."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Accessory, Customer, Phone, Purchase, PurchaseItem


@admin.register(Customer)
class CustomerAdmin(UserAdmin):
    """Покупатели: стандартный UserAdmin + наши поля телефона и даты рождения."""
    list_display = ('username', 'phone', 'birth_date', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Профиль покупателя', {'fields': ('phone', 'birth_date')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Профиль покупателя', {'fields': ('phone', 'birth_date')}),
    )


@admin.register(Phone)
class PhoneAdmin(admin.ModelAdmin):
    list_display = ('brand', 'model', 'ram_gb', 'storage_gb', 'release_year', 'price')
    list_filter = ('brand',)


@admin.register(Accessory)
class AccessoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'type', 'price')
    list_filter = ('type',)


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'created_at', 'total')
    inlines = (PurchaseItemInline,)


@admin.register(PurchaseItem)
class PurchaseItemAdmin(admin.ModelAdmin):
    list_display = ('purchase', 'phone', 'accessory', 'quantity', 'unit_price')
