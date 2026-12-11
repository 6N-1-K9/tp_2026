"""Представления магазина (в MVC Django это контроллеры: принимают запрос,
готовят данные и отдают шаблон)."""
from datetime import date

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CheckoutForm, SignUpForm
from .models import Accessory, Phone, Purchase, PurchaseItem
from .services.pricing import accessory_price, is_birthday, order_total, phone_price


# --- Каталог ---------------------------------------------------------------

def phone_list(request):
    phones = Phone.objects.order_by('brand', 'model')
    return render(request, 'shop/phone_list.html', {'phones': phones})


def accessory_list(request):
    accessories = Accessory.objects.order_by('type', 'name')
    return render(request, 'shop/accessory_list.html', {'accessories': accessories})


# --- Корзина (хранится в сессии как {"phone:3": 2, "acc:5": 1}) -------------

def _product_by_key(kind, pk):
    """Товар по части ключа корзины: kind='phone' → Phone, kind='acc' → Accessory."""
    if kind == 'phone':
        return get_object_or_404(Phone, pk=pk)
    if kind == 'acc':
        return get_object_or_404(Accessory, pk=pk)
    raise Http404('Неизвестный тип товара')


def _cart_lines(cart, today):
    """Разворачивает корзину-словарь в строки для шаблона:
    (ключ, товар, количество, цена за штуку, сумма по строке).
    Цена телефона уже со скидкой «старый флагман» (см. services/pricing.py)."""
    lines = []
    for key, qty in cart.items():
        kind, pk = key.split(':')
        product = _product_by_key(kind, pk)
        if isinstance(product, Phone):
            price = phone_price(product, today)
        else:
            price = product.price
        lines.append((key, product, qty, price, qty * price))
    return lines


def cart_add(request, kind, pk):
    _product_by_key(kind, pk)  # проверяем, что товар существует
    cart = request.session.get('cart', {})
    key = f'{kind}:{pk}'
    cart[key] = cart.get(key, 0) + 1
    request.session['cart'] = cart
    return redirect('cart_detail')


def cart_remove(request, key):
    cart = request.session.get('cart', {})
    cart.pop(key, None)
    request.session['cart'] = cart
    return redirect('cart_detail')


def cart_detail(request):
    today = date.today()
    lines = _cart_lines(request.session.get('cart', {}), today)
    total = order_total([(line[2], line[3]) for line in lines])
    return render(request, 'shop/cart.html', {'lines': lines, 'total': total})


# --- Заказы -----------------------------------------------------------------

@login_required
def checkout(request):
    """Оформление корзины в заказ.

    Правила скидок (см. shop/services/pricing.py):
    1. −20% на смартфоны, вышедшие 2+ года назад — в цене позиции;
    2. −10% на один аксессуар (выбирает покупатель) — если в корзине есть смартфон;
    3. −5% на весь заказ в день рождения покупателя.
    Сначала применяются позиционные скидки, затем — скидка за день рождения.
    """
    cart = request.session.get('cart', {})
    if not cart:
        return redirect('cart_detail')
    today = date.today()
    lines = _cart_lines(cart, today)
    has_phone = any(isinstance(line[1], Phone) for line in lines)
    accessory_choices = [
        (line[0], f'{line[1].name} — {line[3]} руб.')
        for line in lines if isinstance(line[1], Accessory)
    ]

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        form.fields['discounted_accessory'].choices = accessory_choices
        if form.is_valid():
            discounted_key = form.cleaned_data['discounted_accessory'] or None
            if not has_phone:
                # Правило «аксессуар при покупке телефона»: без смартфона
                # в корзине скидки −10% не существует, даже если значение
                # пришло в запросе вручную.
                discounted_key = None
            purchase = Purchase.objects.create(customer=request.user, total=0)
            for key, product, qty, _price, _line_total in lines:
                is_phone = isinstance(product, Phone)
                if is_phone:
                    unit_price = phone_price(product, today)
                else:
                    unit_price = accessory_price(product, discounted=(key == discounted_key))
                PurchaseItem.objects.create(
                    purchase=purchase,
                    phone=product if is_phone else None,
                    accessory=product if not is_phone else None,
                    quantity=qty,
                    unit_price=unit_price,
                )
            purchase.total = order_total(
                [(item.quantity, item.unit_price) for item in purchase.items.all()],
                birthday=is_birthday(request.user, today),
            )
            purchase.save()
            request.session['cart'] = {}
            return redirect('purchase_detail', pk=purchase.pk)
    else:
        form = CheckoutForm()
        form.fields['discounted_accessory'].choices = accessory_choices

    birthday = is_birthday(request.user, today)
    total = order_total([(line[2], line[3]) for line in lines], birthday=birthday)
    return render(request, 'shop/checkout.html', {
        'form': form,
        'lines': lines,
        'has_phone': has_phone,
        'birthday': birthday,
        'total': total,
    })


@login_required
def purchase_list(request):
    """Список заказов текущего покупателя (доступ только после входа)."""
    purchases = Purchase.objects.filter(customer=request.user).order_by('-created_at')
    return render(request, 'shop/purchase_list.html', {'purchases': purchases})


def purchase_detail(request, pk):
    """Детали заказа: позиции с пояснением применённых скидок."""
    purchase = get_object_or_404(Purchase, pk=pk, customer=request.user)
    rows = []
    for item in purchase.items.all():
        product = item.phone if item.phone is not None else item.accessory
        note = ''
        if item.unit_price < product.price:
            note = ('−20%: модель старше 2 лет' if item.phone is not None
                    else '−10%: аксессуар при покупке смартфона')
        rows.append({
            'item': item,
            'catalog_price': product.price,
            'line_total': item.quantity * item.unit_price,
            'note': note,
        })
    return render(request, 'shop/purchase_detail.html', {
        'purchase': purchase,
        'rows': rows,
        'birthday': is_birthday(purchase.customer, purchase.created_at.date()),
    })


# --- Регистрация -------------------------------------------------------------

def signup(request):
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)  # сразу входим после регистрации
            return redirect('phone_list')
    else:
        form = SignUpForm()
    return render(request, 'shop/signup.html', {'form': form})
