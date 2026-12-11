"""Расчёт цен и скидок магазина — все бизнес-правила собраны здесь.

Функции «чистые»: принимают товар/покупателя и дату, не обращаются к БД
и сессиям, поэтому легко покрываются модульными тестами.
"""
from decimal import Decimal

# Параметры правил скидок (доли от цены):
OLD_PHONE_YEARS = 2                      # телефон «старый», если вышел >= 2 лет назад
OLD_PHONE_DISCOUNT = Decimal('0.20')     # −20% на старый телефон
ACCESSORY_DISCOUNT = Decimal('0.10')     # −10% на выбранный аксессуар при покупке телефона
BIRTHDAY_DISCOUNT = Decimal('0.05')      # −5% на весь заказ в день рождения

CENT = Decimal('0.01')


def phone_price(phone, today):
    """Цена телефона со скидкой «старый флагман»: −20%, если модель вышла
    OLD_PHONE_YEARS лет назад или раньше (release_year <= today.year − 2)."""
    if phone.release_year <= today.year - OLD_PHONE_YEARS:
        return (phone.price * (1 - OLD_PHONE_DISCOUNT)).quantize(CENT)
    return phone.price


def accessory_price(accessory, discounted=False):
    """Цена аксессуара. discounted=True включает скидку 10%
    «аксессуар при покупке телефона»."""
    if discounted:
        return (accessory.price * (1 - ACCESSORY_DISCOUNT)).quantize(CENT)
    return accessory.price


def is_birthday(customer, today):
    """True, если сегодня день рождения покупателя (совпадают день и месяц).

    Родившиеся 29 февраля отмечают день рождения 28 февраля в невисокосные годы.
    """
    if customer.birth_date is None:
        return False
    bd = customer.birth_date
    if (bd.month, bd.day) == (2, 29) and not _is_leap(today.year):
        return (today.month, today.day) == (2, 28)
    return (bd.month, bd.day) == (today.month, today.day)


def order_total(lines, birthday=False):
    """Итог заказа. lines — пары (количество, цена за штуку).

    Позиционные скидки уже учтены в ценах позиций, поэтому сначала просто
    суммируем позиции, затем при birthday=True вычитаем 5% за день рождения.
    """
    # Начальное значение Decimal('0') обязательно: sum() пустого списка
    # вернула бы int, у которого нет quantize.
    total = sum((qty * price for qty, price in lines), Decimal('0'))
    if birthday:
        total *= 1 - BIRTHDAY_DISCOUNT
    return total.quantize(CENT)


def _is_leap(year):
    """Високосный ли год (правило григорианского календаря)."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
