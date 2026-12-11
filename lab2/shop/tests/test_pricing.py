"""Модульные тесты бизнес-правил скидок (shop/services/pricing.py).

Функции чистые — БД не нужна, товар имитируем простым объектом.
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase

from shop.services.pricing import (
    accessory_price, is_birthday, order_total, phone_price)


def make_phone(release_year, price='1000.00'):
    return SimpleNamespace(release_year=release_year, price=Decimal(price))


def make_accessory(price='1000.00'):
    return SimpleNamespace(price=Decimal(price))


class PhonePriceTests(TestCase):
    """Скидка «старый флагман»: −20% на телефоны, вышедшие 2+ года назад."""

    def test_new_phone_full_price(self):
        phone = make_phone(release_year=2026)
        self.assertEqual(phone_price(phone, date(2026, 12, 11)), Decimal('1000.00'))

    def test_last_year_phone_full_price(self):
        # Вышел год назад — скидки ещё нет (граница ровно 2 года).
        phone = make_phone(release_year=2025)
        self.assertEqual(phone_price(phone, date(2026, 12, 11)), Decimal('1000.00'))

    def test_exactly_two_years_old_gets_discount(self):
        # Ровно 2 года назад — скидка уже действует.
        phone = make_phone(release_year=2024)
        self.assertEqual(phone_price(phone, date(2026, 12, 11)), Decimal('800.00'))

    def test_very_old_phone_gets_discount(self):
        phone = make_phone(release_year=2021, price='44990.00')
        self.assertEqual(phone_price(phone, date(2026, 12, 11)), Decimal('35992.00'))


class AccessoryPriceTests(TestCase):
    """Скидка «аксессуар при покупке телефона»: −10% выбранному аксессуару."""

    def test_full_price_without_discount(self):
        self.assertEqual(accessory_price(make_accessory(), discounted=False),
                         Decimal('1000.00'))

    def test_discounted_price(self):
        self.assertEqual(accessory_price(make_accessory('1490.00'), discounted=True),
                         Decimal('1341.00'))


class IsBirthdayTests(TestCase):
    """Скидка за день рождения: совпадение дня и месяца."""

    def test_birthday_matches(self):
        customer = SimpleNamespace(birth_date=date(1995, 6, 20))
        self.assertTrue(is_birthday(customer, date(2026, 6, 20)))

    def test_wrong_day(self):
        customer = SimpleNamespace(birth_date=date(1995, 6, 20))
        self.assertFalse(is_birthday(customer, date(2026, 6, 21)))

    def test_same_month_different_year_is_not_enough(self):
        customer = SimpleNamespace(birth_date=date(1995, 6, 20))
        self.assertFalse(is_birthday(customer, date(2026, 7, 20)))

    def test_empty_birth_date_never_matches(self):
        customer = SimpleNamespace(birth_date=None)
        self.assertFalse(is_birthday(customer, date(2026, 12, 11)))

    def test_feb_29_celebrated_feb_28_in_non_leap_year(self):
        # Родился 29.02.2000; в 2026 (невисокосный) праздник 28.02.
        customer = SimpleNamespace(birth_date=date(2000, 2, 29))
        self.assertTrue(is_birthday(customer, date(2026, 2, 28)))
        self.assertFalse(is_birthday(customer, date(2026, 3, 1)))

    def test_feb_29_celebrated_feb_29_in_leap_year(self):
        customer = SimpleNamespace(birth_date=date(2000, 2, 29))
        self.assertTrue(is_birthday(customer, date(2028, 2, 29)))


class OrderTotalTests(TestCase):
    """Итог заказа: сумма позиций, затем −5% в день рождения."""

    def test_total_is_sum_of_lines(self):
        lines = [(1, Decimal('800.00')), (2, Decimal('790.00'))]
        self.assertEqual(order_total(lines), Decimal('2380.00'))

    def test_quantity_is_multiplied(self):
        self.assertEqual(order_total([(3, Decimal('100.00'))]), Decimal('300.00'))

    def test_birthday_discount_applied_to_total(self):
        lines = [(1, Decimal('800.00')), (1, Decimal('1341.00')), (1, Decimal('790.00'))]
        # 800 + 1341 + 790 = 2931; −5% → 2784.45
        self.assertEqual(order_total(lines, birthday=True), Decimal('2784.45'))

    def test_full_stacking_example(self):
        # Старый телефон 44990 → 35992 (−20%), аксессуар 1490 → 1341 (−10%),
        # кабель 790 без скидки; позиционная сумма 38123; ДР −5% → 36216.85.
        lines = [(1, Decimal('35992.00')), (1, Decimal('1341.00')), (1, Decimal('790.00'))]
        self.assertEqual(order_total(lines, birthday=True), Decimal('36216.85'))
