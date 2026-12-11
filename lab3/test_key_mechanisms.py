"""Осмысленные pytest-тесты ключевых механизмов магазина смартфонов (лаб. 3).

Проверяются не тривиальные операции («сумма складывает»), а механизмы, от которых
зависит корректность и безопасность приложения:

1. Композиция правил скидок — точный итог до копейки (Decimal) при одновременном
   срабатывании всех трёх правил.
2. Серверная валидация правила «−10% только при наличии смартфона» — поддельный
   запрос не приносит скидку.
3. Граница правила «старый флагман» (ровно 2 года) — параметризованный тест.
4. Правило дня рождения 29 февраля — изоляция времени через мок date.today().
5. Изоляция корзин между сессиями пользователей + сохранение корзины при входе.
6. Изоляция заказов: доступ только владельцу, защита анонима.
7. Консистентность «корзина → заказ»: целостность позиций, очистка, отсутствие
   повторного заказа.
8. Безопасность аутентификации: пароль хранится только в виде хеша.
"""
from datetime import date
from decimal import Decimal
from unittest import mock

import pytest
from django.test import Client

from conftest import PASSWORD, add_to_cart
from shop.models import Customer, Phone, Purchase


@pytest.mark.django_db
def test_checkout_stacks_all_three_discounts_exactly(logged_client, customer,
                                                     old_phone, charger):
    """Механизм: композиция правил скидок с точностью Decimal до копейки.

    Именинник (ДР = сегодня) покупает старый телефон (−20%) и выбранный
    аксессуар (−10%): 44990→35992, 2990→2691, сумма 38683, −5% за ДР → 36748.85.
    """
    customer.birth_date = date(2004, date.today().month, date.today().day)
    customer.save()
    add_to_cart(logged_client, 'phone', old_phone)
    add_to_cart(logged_client, 'acc', charger)

    response = logged_client.post('/checkout/', {'discounted_accessory': f'acc:{charger.pk}'})
    assert response.status_code == 302

    purchase = Purchase.objects.get()
    phone_item = purchase.items.get(phone=old_phone)
    acc_item = purchase.items.get(accessory=charger)
    assert phone_item.unit_price == Decimal('35992.00')      # 44990 × 0.80
    assert acc_item.unit_price == Decimal('2691.00')         # 2990 × 0.90
    assert purchase.total == Decimal('36748.85')             # (35992 + 2691) × 0.95


@pytest.mark.django_db
def test_forged_accessory_discount_is_ignored_without_phone(logged_client, charger):
    """Механизм: серверная валидация — клиент не управляет скидкой.

    В корзине только аксессуар, но в POST вручную подставлен ключ
    discounted_accessory (как это сделал бы «атакующий» браузером).
    Сервер обязан проигнорировать скидку: цена позиции остаётся полной.
    """
    add_to_cart(logged_client, 'acc', charger)
    logged_client.post('/checkout/', {'discounted_accessory': f'acc:{charger.pk}'})

    purchase = Purchase.objects.get()
    item = purchase.items.get()
    assert item.unit_price == Decimal('2990.00')   # скидки −10% нет
    assert purchase.total == Decimal('2990.00')


@pytest.mark.django_db
@pytest.mark.parametrize('years_ago, discounted', [
    (2, True),    # ровно 2 года назад → граница, скидка уже действует
    (1, False),   # прошлогодняя модель → скидки ещё нет
    (0, False),   # новинка текущего года → скидки нет
])
def test_old_phone_discount_boundary(client, charger, years_ago, discounted):
    """Механизм: граница правила «старый флагман» (release_year <= today.year − 2).

    Параметризация проверяет саму границу: 2 года — скидка есть, 1 год и меньше — нет.
    """
    phone = Phone.objects.create(
        brand=Phone.Brand.APPLE, model='iPhone 13', ram_gb=4, storage_gb=128,
        release_year=date.today().year - years_ago, price=Decimal('44990.00'))
    user = Customer.objects.create_user(
        username='buyer', password=PASSWORD, phone='+79009990000')
    client.force_login(user)
    add_to_cart(client, 'phone', phone)
    client.post('/checkout/', {})

    item = Purchase.objects.get().items.get()
    assert item.unit_price == (Decimal('35992.00') if discounted else Decimal('44990.00'))


@pytest.mark.django_db
def test_birthday_feb29_celebrated_on_feb28(client, feb29_customer, charger):
    """Механизм: правило дня рождения зависит от даты покупки, включая 29 февраля.

    Покупатель родился 29.02.2000. Мокаем shop.views.date.today() (изоляция
    времени): 28.02.2026 (невисокосный год) — скидка −5% действует,
    01.03.2026 — не действует.
    """
    client.force_login(feb29_customer)

    def checkout_on(day):
        add_to_cart(client, 'acc', charger)
        fake_date = mock.MagicMock(today=mock.Mock(return_value=date(2026, 2, day)))
        with mock.patch('shop.views.date', fake_date):
            response = client.post('/checkout/', {})
        assert response.status_code == 302

    checkout_on(28)   # 28.02.2026: день рождения «29.02» празднуется 28-го
    purchase = Purchase.objects.get()
    assert purchase.total == Decimal('2840.50')    # 2990 × 0.95
    assert purchase.items.get().unit_price == Decimal('2990.00')  # позиционной скидки нет

    checkout_on(1)    # 01.03.2026: уже не день рождения
    assert Purchase.objects.count() == 2
    assert Purchase.objects.order_by('pk').last().total == Decimal('2990.00')


@pytest.mark.django_db
def test_carts_are_isolated_between_sessions_and_survive_login(old_phone, charger, customer):
    """Механизм: корзина живёт в сессии и не смешивается между пользователями,
    при этом данные сессии переживают вход (cycle_key сохраняет содержимое)."""
    first, second = Client(), Client()

    add_to_cart(first, 'phone', old_phone)
    add_to_cart(first, 'acc', charger)

    # Корзина первого заполнена, у второго — пуста
    assert first.session['cart'] == {f'phone:{old_phone.pk}': 1, f'acc:{charger.pk}': 1}
    assert second.session.get('cart', {}) == {}
    page = second.get('/cart/')
    assert page.status_code == 200
    assert 'Корзина пуста' in page.content.decode()

    # Вход в аккаунт не стирает корзину (session.cycle_key сохраняет данные)
    first.force_login(customer)
    assert first.session['cart'] == {f'phone:{old_phone.pk}': 1, f'acc:{charger.pk}': 1}


@pytest.mark.django_db
def test_purchases_visible_only_to_their_owner(logged_client, old_phone):
    """Механизм: изоляция данных покупателей.

    Аноним не попадает в раздел заказов (редирект на логин); владелец видит
    свой заказ; другой пользователь получает 404 по чужому pk и не видит заказ
    в своём списке. Все «роли» используют независимые HTTP-клиенты."""
    anon, stranger_client = Client(), Client()

    add_to_cart(logged_client, 'phone', old_phone)
    logged_client.post('/checkout/', {})
    purchase = Purchase.objects.get()

    # Аноним — редирект на страницу входа
    response = anon.get('/purchases/')
    assert response.status_code == 302
    assert '/accounts/login/' in response['Location']

    # Другой пользователь не видит чужой заказ
    stranger = Customer.objects.create_user(
        username='mallory', password=PASSWORD, phone='+79004445566')
    stranger_client.force_login(stranger)
    assert stranger_client.get(f'/purchases/{purchase.pk}/').status_code == 404
    list_page = stranger_client.get('/purchases/')
    assert list_page.status_code == 200
    assert f'/purchases/{purchase.pk}/' not in list_page.content.decode()

    # Владелец видит свой заказ
    assert logged_client.get(f'/purchases/{purchase.pk}/').status_code == 200


@pytest.mark.django_db
def test_checkout_transforms_cart_into_consistent_order(logged_client, old_phone,
                                                        charger):
    """Механизм: атомарное превращение корзины в заказ и защита от повторного
    оформления: ровно одна из двух FK у позиции, количества перенесены,
    корзина очищена, повторный чекаут не создаёт второй заказ."""
    add_to_cart(logged_client, 'phone', old_phone, times=2)
    add_to_cart(logged_client, 'acc', charger)
    response = logged_client.post('/checkout/', {})
    purchase = Purchase.objects.get()

    items = list(purchase.items.all())
    assert len(items) == 2
    for item in items:
        # Ровно одна из двух внешних ссылок заполнена
        assert (item.phone is None) != (item.accessory is None)
    assert purchase.items.get(phone=old_phone).quantity == 2
    assert purchase.items.get(accessory=charger).quantity == 1

    # Корзина очищена, повторный чекаут не создаёт дубликат заказа
    assert logged_client.session.get('cart', {}) == {}
    response = logged_client.post('/checkout/', {})
    assert response.status_code == 302
    assert response['Location'] == '/cart/'
    assert Purchase.objects.count() == 1


@pytest.mark.django_db
def test_signup_stores_password_only_as_hash(client):
    """Механизм: безопасность аутентификации — в БД не хранится открытый пароль.

    После регистрации поле password содержит хеш Django (pbkdf2_sha256$...),
    а не введённую строку; при этом check_password сверяет пароль корректно."""
    form_data = {
        'username': 'newuser',
        'phone': '+79001230000',
        'birth_date': '1999-03-10',
        'password1': 'Sup3rSecret!',
        'password2': 'Sup3rSecret!',
    }
    response = client.post('/signup/', form_data)
    assert response.status_code == 302  # регистрация успешна, выполнен авто-вход

    from shop.models import Customer
    user = Customer.objects.get(username='newuser')
    assert user.password != form_data['password1']
    assert user.password.startswith('pbkdf2_sha256$')
    assert user.check_password(form_data['password1'])
