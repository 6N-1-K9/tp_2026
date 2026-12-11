"""Представления магазина (в MVC Django это контроллеры: принимают запрос,
готовят данные и отдают шаблон)."""
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import SignUpForm
from .models import Accessory, Phone, Purchase, PurchaseItem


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


def _cart_lines(cart):
    """Разворачивает корзину-словарь в строки для шаблона:
    (ключ, товар, количество, цена за штуку, сумма по строке)."""
    lines = []
    for key, qty in cart.items():
        kind, pk = key.split(':')
        product = _product_by_key(kind, pk)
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
    lines = _cart_lines(request.session.get('cart', {}))
    total = sum(line[4] for line in lines)
    return render(request, 'shop/cart.html', {'lines': lines, 'total': total})


# --- Заказы -----------------------------------------------------------------

@login_required
def checkout(request):
    """Оформление корзины: создаём Purchase + PurchaseItem, очищаем корзину."""
    cart = request.session.get('cart', {})
    if not cart:
        return redirect('cart_detail')
    lines = _cart_lines(cart)
    if request.method == 'POST':
        purchase = Purchase.objects.create(customer=request.user, total=0)
        for key, product, qty, price, _ in lines:
            is_phone = isinstance(product, Phone)
            PurchaseItem.objects.create(
                purchase=purchase,
                phone=product if is_phone else None,
                accessory=product if not is_phone else None,
                quantity=qty,
                unit_price=price,
            )
        purchase.total = sum(line[4] for line in lines)
        purchase.save()
        request.session['cart'] = {}
        return redirect('purchase_detail', pk=purchase.pk)
    total = sum(line[4] for line in lines)
    return render(request, 'shop/checkout.html', {'lines': lines, 'total': total})


def purchase_list(request):
    purchases = Purchase.objects.filter(customer=request.user).order_by('-created_at')
    return render(request, 'shop/purchase_list.html', {'purchases': purchases})


def purchase_detail(request, pk):
    purchase = get_object_or_404(Purchase, pk=pk, customer=request.user)
    return render(request, 'shop/purchase_detail.html', {'purchase': purchase})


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
