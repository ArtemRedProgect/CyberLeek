from decimal import Decimal
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Profile, Review

class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True, label='Электронная почта')
    phone = forms.CharField(max_length=20, required=False, label='Телефон (необязательно)')

    class Meta:
        model = User
        fields = ('username', 'email', 'phone', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже зарегистрирован.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            user.profile.phone = self.cleaned_data.get('phone', '')
            user.profile.save()
        return user

class ReviewForm(forms.ModelForm):
    RATING_CHOICES = [
        (5, '5 — Отлично'),
        (4, '4 — Хорошо'),
        (3, '3 — Нормально'),
        (2, '2 — Так себе'),
        (1, '1 — Плохо'),
    ]

    rating = forms.ChoiceField(
        choices=RATING_CHOICES,
        label='Оценка зоны',
        widget=forms.Select(attrs={'class': 'form-select bg-black text-light border-secondary'})
    )
    text = forms.CharField(
        label='Ваш отзыв',
        widget=forms.Textarea(attrs={
            'class': 'form-control bg-black text-light border-secondary',
            'rows': 3,
            'placeholder': 'Напишите, как прошло время в этой зоне: железо, девайсы, атмосфера и т.д.'
        })
    )

    class Meta:
        model = Review
        fields = ('rating', 'text')

    def clean_rating(self):
        return int(self.cleaned_data['rating'])

class BalanceTopUpForm(forms.Form):
    amount = forms.DecimalField(
        min_value=Decimal('5.00'),
        max_value=Decimal('1000.00'),
        decimal_places=2,
        label='Сумма пополнения (BYN)',
        widget=forms.NumberInput(attrs={
            'class': 'form-control bg-black text-light border-secondary mono',
            'step': '1.00',
            'min': '5',
            'max': '1000',
            'placeholder': 'Например: 25.00',
            'id': 'topup-amount-input',
        })
    )

class ProfileUpdateForm(forms.ModelForm):
    phone = forms.CharField(
        max_length=20,
        required=False,
        label='Контактный телефон',
        widget=forms.TextInput(attrs={
            'class': 'form-control bg-black text-light border-secondary mono',
            'placeholder': '+375 (29) 000-00-00',
        })
    )

    class Meta:
        model = Profile
        fields = ('phone',)
