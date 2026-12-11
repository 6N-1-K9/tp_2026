"""Формы магазина."""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Customer


class SignUpForm(UserCreationForm):
    """Форма регистрации покупателя: логин и пароли даёт Django, мы добавляем
    телефон и дату рождения."""
    phone = forms.CharField(label='Телефон', max_length=20)
    birth_date = forms.DateField(
        label='Дата рождения',
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
        help_text='Нужна для скидки 5% в день рождения',
    )

    class Meta(UserCreationForm.Meta):
        model = Customer
        fields = ('username', 'phone', 'birth_date')


class CheckoutForm(forms.Form):
    """Форма оформления заказа: выбор аксессуара, на который распространяется
    скидка 10% «аксессуар при покупке телефона» (варианты подставляет view)."""
    discounted_accessory = forms.ChoiceField(
        label='Аксессуар со скидкой 10% (при покупке смартфона)',
        required=False,
        widget=forms.RadioSelect,
    )
