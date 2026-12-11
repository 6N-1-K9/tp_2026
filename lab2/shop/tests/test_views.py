"""Тесты представлений: каталог, корзина, оформление заказа, регистрация."""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from shop.models import Accessory, Customer, Phone, Purchase


def _make_phone(model, release_year, price):
    return Phone.objects.create(
        brand=Phone.Brand.GOOGLE, model=model, ram_gb=8, storage_gb=128,
        release_year=release_year, price=Decimal(price))


class CatalogViewsTests(TestCase):
    def setUp(self):
        self.phone = _make_phone('Pixel 10', date.today().year, '79990.00')
        self.acc = Accessory.objects.create(
            name='Чехол силиконовый', type=Accessory.Type.CASE,
            price=Decimal('1490.00'))

    def test_phone_list_shows_catalog(self):
        r = self.client.get('/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Pixel 10')
        self.assertContains(r, '79990')

    def test_accessory_list_shows_catalog(self):
        r = self.client.get('/accessories/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Чехол силиконовый')


class CartTests(TestCase):
    def setUp(self):
        self.phone = _make_phone('Pixel 10', date.today().year, '79990.00')

    def test_cart_add_creates_line(self):
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        self.assertEqual(self.client.session['cart'], {f'phone:{self.phone.pk}': 1})

    def test_cart_add_twice_increments_quantity(self):
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        self.assertEqual(self.client.session['cart'], {f'phone:{self.phone.pk}': 2})

    def test_cart_remove_clears_line(self):
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        self.client.get(f'/cart/remove/phone:{self.phone.pk}/')
        self.assertEqual(self.client.session['cart'], {})

    def test_cart_add_unknown_product_404(self):
        r = self.client.get('/cart/add/phone/99999/')
        self.assertEqual(r.status_code, 404)

    def test_cart_add_unknown_kind_404(self):
        r = self.client.get('/cart/add/table/1/')
        self.assertEqual(r.status_code, 404)

    def test_cart_detail_shows_total(self):
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        self.client.get(f'/cart/add/phone/{self.phone.pk}/')
        r = self.client.get('/cart/')
        # 79990 × 2 (формат числа зависит от локали — ru: "159980,00")
        self.assertContains(r, '159980')


class CheckoutTests(TestCase):
    def setUp(self):
        today = date.today()
        self.today = today
        self.user = Customer.objects.create_user(
            username='buyer', password='pwd12345', phone='+79000000001')
        # «Старый» телефон (вышел ровно 2 года назад) и новинка этого года.
        self.old_phone = _make_phone('Pixel 8', today.year - 2, '44990.00')
        self.new_phone = _make_phone('Pixel 10', today.year, '79990.00')
        self.charger = Accessory.objects.create(
            name='Зарядное устройство 45W', type=Accessory.Type.CHARGER,
            price=Decimal('2990.00'))

    def test_checkout_requires_login(self):
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        r = self.client.get('/checkout/')
        self.assertEqual(r.status_code, 302)
        self.assertIn('/accounts/login/', r['Location'])

    def test_checkout_empty_cart_redirects_to_cart(self):
        self.client.force_login(self.user)
        r = self.client.get('/checkout/')
        self.assertRedirects(r, '/cart/')

    def test_checkout_page_offers_accessory_choice(self):
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        self.client.get(f'/cart/add/acc/{self.charger.pk}/')
        r = self.client.get('/checkout/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Аксессуар со скидкой')

    def test_checkout_creates_purchase_and_clears_cart(self):
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        self.client.get(f'/cart/add/acc/{self.charger.pk}/')
        r = self.client.post('/checkout/', {'discounted_accessory': f'acc:{self.charger.pk}'})
        purchase = Purchase.objects.get()
        self.assertRedirects(r, f'/purchases/{purchase.pk}/')
        self.assertEqual(purchase.customer, self.user)
        self.assertEqual(purchase.items.count(), 2)
        # Корзина очищена
        self.assertEqual(self.client.session['cart'], {})

    def test_discounts_stacked_birthday_old_phone_accessory(self):
        # Именинник покупает старый телефон и выбранный аксессуар:
        # 44990 → −20% = 35992; 2990 → −10% = 2691; сумма 38683; −5% за ДР → 36748.85.
        self.user.birth_date = date(2000, self.today.month, self.today.day)
        self.user.save()
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        self.client.get(f'/cart/add/acc/{self.charger.pk}/')
        self.client.post('/checkout/', {'discounted_accessory': f'acc:{self.charger.pk}'})
        purchase = Purchase.objects.get()
        self.assertEqual(purchase.total, Decimal('36748.85'))
        phone_item = purchase.items.get(phone=self.old_phone)
        acc_item = purchase.items.get(accessory=self.charger)
        self.assertEqual(phone_item.unit_price, Decimal('35992.00'))
        self.assertEqual(acc_item.unit_price, Decimal('2691.00'))

    def test_accessory_without_phone_has_no_discount(self):
        # В корзине нет смартфона — скидки −10% не должно быть.
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/acc/{self.charger.pk}/')
        self.client.post('/checkout/', {'discounted_accessory': f'acc:{self.charger.pk}'})
        purchase = Purchase.objects.get()
        self.assertEqual(purchase.total, Decimal('2990.00'))

    def test_purchase_detail_forbidden_for_other_customers(self):
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        self.client.post('/checkout/', {})
        purchase = Purchase.objects.get()
        other = Customer.objects.create_user(username='hacker', password='pwd12345', phone='+79000000002')
        self.client.force_login(other)
        r = self.client.get(f'/purchases/{purchase.pk}/')
        self.assertEqual(r.status_code, 404)

    def test_purchase_list_only_own_orders(self):
        self.client.force_login(self.user)
        self.client.get(f'/cart/add/phone/{self.old_phone.pk}/')
        self.client.post('/checkout/', {})
        other = Customer.objects.create_user(username='other', password='pwd12345', phone='+79000000003')
        self.client.force_login(other)
        r = self.client.get('/purchases/')
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, f'/purchases/{Purchase.objects.get().pk}/')


class AuthTests(TestCase):
    def test_login_page_accessible(self):
        r = self.client.get('/accounts/login/')
        self.assertEqual(r.status_code, 200)

    def test_signup_creates_user_and_logs_in(self):
        r = self.client.post('/signup/', {
            'username': 'newbie',
            'phone': '+79009999999',
            'birth_date': '2001-08-10',
            'password1': 'Sup3rSecret!',
            'password2': 'Sup3rSecret!',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Customer.objects.filter(username='newbie').exists())
        self.assertContains(r, 'newbie')  # вошедший пользователь виден в шапке

    def test_signup_rejects_duplicate_phone(self):
        Customer.objects.create_user(username='first', password='pwd12345', phone='+79008888888')
        r = self.client.post('/signup/', {
            'username': 'second',
            'phone': '+79008888888',
            'password1': 'Sup3rSecret!',
            'password2': 'Sup3rSecret!',
        })
        self.assertEqual(r.status_code, 200)
        self.assertFormError(r.context['form'], 'phone', 'Пользователь с таким Телефон уже существует.')
        self.assertEqual(Customer.objects.filter(username='second').count(), 0)
