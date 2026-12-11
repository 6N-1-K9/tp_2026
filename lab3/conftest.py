"""Общие фикстуры pytest для тестирования ключевых механизмов магазина (лаб. 2)."""
from datetime import date
from decimal import Decimal

import pytest

from shop.models import Accessory, Customer, Phone

PASSWORD = 'Strong1234!'


@pytest.fixture
def customer(db):
    """Покупатель с датой рождения, не совпадающей с текущей."""
    return Customer.objects.create_user(
        username='anna', password=PASSWORD, phone='+79001112233',
        birth_date=date(2001, 6, 15))


@pytest.fixture
def feb29_customer(db):
    """Покупатель, родившийся 29 февраля (високосный 2000-й год)."""
    return Customer.objects.create_user(
        username='leo', password=PASSWORD, phone='+79002223344',
        birth_date=date(2000, 2, 29))


@pytest.fixture
def old_phone(db):
    """«Старый флагман»: вышел ровно 2 года назад — скидка −20% действует."""
    return Phone.objects.create(
        brand=Phone.Brand.GOOGLE, model='Pixel 8', ram_gb=8, storage_gb=128,
        release_year=date.today().year - 2, price=Decimal('44990.00'))


@pytest.fixture
def new_phone(db):
    """Новинка текущего года — скидки −20% быть не должно."""
    return Phone.objects.create(
        brand=Phone.Brand.SAMSUNG, model='Galaxy S26', ram_gb=12, storage_gb=256,
        release_year=date.today().year, price=Decimal('89990.00'))


@pytest.fixture
def charger(db):
    """Аксессуар за 2990 руб. (скидка −10% даст 2691)."""
    return Accessory.objects.create(
        name='Зарядное устройство 45W', type=Accessory.Type.CHARGER,
        price=Decimal('2990.00'))


def add_to_cart(client, kind, product, times=1):
    """Кладёт товар в корзину клиента times раз (как это делает браузер)."""
    for _ in range(times):
        response = client.get(f'/cart/add/{kind}/{product.pk}/')
        assert response.status_code == 302


@pytest.fixture
def logged_client(client, customer):
    """Клиент с выполненным входом под покупателем customer."""
    client.force_login(customer)
    return client
