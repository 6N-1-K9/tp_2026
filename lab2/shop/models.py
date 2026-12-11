"""Модели магазина смартфонов (в MVC это слой Model)."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class Customer(AbstractUser):
    """Покупатель магазина.

    Логин/пароль/сессии обеспечивает Django (AbstractUser), мы добавляем
    телефон (уникальный) и дату рождения — она нужна для скидки 5% в день рождения.
    """
    phone = models.CharField('Телефон', max_length=20, unique=True)
    birth_date = models.DateField('Дата рождения', null=True, blank=True)

    def __str__(self):
        return self.username


class Phone(models.Model):
    """Смартфон в каталоге."""

    class Brand(models.TextChoices):
        GOOGLE = 'Google'
        SAMSUNG = 'Samsung'
        APPLE = 'Apple'
        NOTHING = 'Nothing'
        XIAOMI = 'Xiaomi'

    brand = models.CharField('Бренд', max_length=50, choices=Brand.choices)
    model = models.CharField('Модель', max_length=100)
    ram_gb = models.PositiveIntegerField('ОЗУ, ГБ')
    storage_gb = models.PositiveIntegerField('ПЗУ, ГБ')
    release_year = models.PositiveIntegerField('Год выхода')
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('brand', 'model', 'ram_gb', 'storage_gb'),
                name='unique_phone_configuration',
            ),
        ]

    def __str__(self):
        return f'{self.brand} {self.model} ({self.ram_gb}/{self.storage_gb} ГБ, {self.release_year})'


class Accessory(models.Model):
    """Аксессуар: чехол, защитное стекло, блок питания, кабель и т.п."""

    class Type(models.TextChoices):
        CASE = 'Чехол'
        GLASS = 'Защитное стекло'
        CHARGER = 'Блок питания'
        CABLE = 'Кабель'
        HEADPHONES = 'Наушники'

    name = models.CharField('Название', max_length=100)
    type = models.CharField('Тип', max_length=50, choices=Type.choices)
    price = models.DecimalField('Цена', max_digits=10, decimal_places=2)

    def __str__(self):
        return self.name


class Purchase(models.Model):
    """Оформленный заказ: покупатель, дата оформления и итоговая сумма (со скидками)."""
    customer = models.ForeignKey(
        Customer, on_delete=models.CASCADE, verbose_name='Покупатель', related_name='purchases')
    created_at = models.DateTimeField('Дата оформления', auto_now_add=True)
    total = models.DecimalField('Итого к оплате', max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f'Заказ №{self.pk} ({self.customer})'


class PurchaseItem(models.Model):
    """Позиция заказа — либо смартфон, либо аксессуар (ровно одна из двух FK заполнена)."""
    purchase = models.ForeignKey(
        Purchase, on_delete=models.CASCADE, related_name='items')
    phone = models.ForeignKey(Phone, on_delete=models.CASCADE, null=True, blank=True)
    accessory = models.ForeignKey(Accessory, on_delete=models.CASCADE, null=True, blank=True)
    quantity = models.PositiveSmallIntegerField('Количество', default=1)
    unit_price = models.DecimalField('Цена за штуку (со скидкой)', max_digits=10, decimal_places=2)

    def __str__(self):
        product = self.phone if self.phone is not None else self.accessory
        return f'{product} × {self.quantity}'
