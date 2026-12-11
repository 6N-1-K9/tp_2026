"""Тесты моделей магазина."""
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from shop.models import Accessory, Customer, Phone, Purchase, PurchaseItem


class PhoneModelTests(TestCase):
    def setUp(self):
        self.phone = Phone.objects.create(
            brand=Phone.Brand.GOOGLE, model='Pixel 8',
            ram_gb=8, storage_gb=128, release_year=2023, price=Decimal('44990.00'))

    def test_fields_values(self):
        phone = Phone.objects.get(pk=self.phone.pk)
        self.assertEqual(phone.brand, 'Google')
        self.assertEqual(phone.model, 'Pixel 8')
        self.assertEqual(phone.ram_gb, 8)
        self.assertEqual(phone.storage_gb, 128)
        self.assertEqual(phone.release_year, 2023)
        self.assertEqual(phone.price, Decimal('44990.00'))

    def test_str(self):
        self.assertIn('Pixel 8', str(self.phone))

    def test_same_configuration_is_unique(self):
        # Товар с той же связкой бренд/модель/ОЗУ/ПЗУ создать нельзя.
        with self.assertRaises(IntegrityError):
            Phone.objects.create(
                brand=Phone.Brand.GOOGLE, model='Pixel 8',
                ram_gb=8, storage_gb=128, release_year=2023, price=Decimal('1.00'))

    def test_same_model_other_config_is_allowed(self):
        phone = Phone.objects.create(
            brand=Phone.Brand.GOOGLE, model='Pixel 8',
            ram_gb=12, storage_gb=256, release_year=2023, price=Decimal('54990.00'))
        self.assertEqual(Phone.objects.filter(model='Pixel 8').count(), 2)


class CustomerModelTests(TestCase):
    def test_phone_is_unique(self):
        Customer.objects.create_user(
            username='a', password='pwd12345', phone='+79001111111')
        with self.assertRaises(IntegrityError):
            Customer.objects.create_user(
                username='b', password='pwd12345', phone='+79001111111')

    def test_birth_date_optional(self):
        user = Customer.objects.create_user(username='c', password='pwd12345', phone='123')
        self.assertIsNone(user.birth_date)


class AccessoryModelTests(TestCase):
    def test_fields_and_str(self):
        acc = Accessory.objects.create(
            name='Зарядное устройство 45W',
            type=Accessory.Type.CHARGER, price=Decimal('2990.00'))
        self.assertEqual(acc.type, 'Блок питания')
        self.assertEqual(str(acc), 'Зарядное устройство 45W')


class PurchaseModelTests(TestCase):
    def test_purchase_with_items(self):
        user = Customer.objects.create_user(username='d', password='pwd12345', phone='456')
        phone = Phone.objects.create(
            brand=Phone.Brand.APPLE, model='iPhone 13',
            ram_gb=4, storage_gb=128, release_year=2021, price=Decimal('39990.00'))
        acc = Accessory.objects.create(
            name='Кабель', type=Accessory.Type.CABLE, price=Decimal('790.00'))
        purchase = Purchase.objects.create(customer=user, total=Decimal('47070.00'))
        item_phone = PurchaseItem.objects.create(
            purchase=purchase, phone=phone, quantity=1, unit_price=Decimal('31992.00'))
        item_acc = PurchaseItem.objects.create(
            purchase=purchase, accessory=acc, quantity=2, unit_price=Decimal('711.00'))
        self.assertEqual(purchase.items.count(), 2)
        self.assertIn('iPhone 13', str(item_phone))
        self.assertIn('× 2', str(item_acc))
        # Позиция телефона не ссылается на аксессуар и наоборот
        self.assertIsNone(item_phone.accessory)
        self.assertIsNone(item_acc.phone)
