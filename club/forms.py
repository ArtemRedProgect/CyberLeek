from decimal import Decimal
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Booking, Computer, Profile, Review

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

class BookingForm(forms.Form):
    HOUR_CHOICES = [(h, f'{h:02d}:00') for h in range(24)]
    DURATION_CHOICES = [(d, f'{d} ч.') for d in range(1, 13)]
    PAYMENT_CHOICES = [
        ('wallet', 'Баланс кошелька'),
        ('subscription', 'Абонемент'),
    ]

    computer = forms.ModelChoiceField(
        queryset=Computer.objects.filter(is_active=True).select_related('zone').order_by('zone__price_per_hour', 'id'),
        label='Игровая зона и компьютер',
        empty_label='— Выберите свободный ПК —',
        widget=forms.Select(attrs={'class': 'form-select bg-black text-light border-secondary mono'})
    )
    date = forms.DateField(
        label='Дата сессии',
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'form-control bg-black text-light border-secondary mono',
        })
    )
    start_hour = forms.TypedChoiceField(
        choices=HOUR_CHOICES,
        coerce=int,
        label='Время начала',
        widget=forms.Select(attrs={'class': 'form-select bg-black text-light border-secondary mono'})
    )
    duration = forms.TypedChoiceField(
        choices=DURATION_CHOICES,
        coerce=int,
        initial=2,
        label='Длительность (часов)',
        widget=forms.Select(attrs={'class': 'form-select bg-black text-light border-secondary mono'})
    )
    payment_method = forms.ChoiceField(
        choices=PAYMENT_CHOICES,
        initial='wallet',
        required=False,
        label='Способ оплаты',
    )
    promo_code = forms.CharField(
        max_length=30,
        required=False,
        label='Промокод на скидку',
        widget=forms.TextInput(attrs={
            'class': 'form-control bg-black text-light border-secondary mono',
            'placeholder': 'Например: CYBER10',
            'id': 'promoCodeInput',
        })
    )
    subscription_id = forms.IntegerField(
        required=False,
        label='Активный абонемент',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date'].widget.attrs['min'] = timezone.localdate().isoformat()

    def clean_payment_method(self):
        return self.cleaned_data.get('payment_method') or 'wallet'

    def clean_promo_code(self):
        return (self.cleaned_data.get('promo_code') or '').strip().upper()

    def clean(self):
        cleaned_data = super().clean()
        computer = cleaned_data.get('computer')
        booking_date = cleaned_data.get('date')
        start_hour = cleaned_data.get('start_hour')
        duration = cleaned_data.get('duration')
        payment_method = cleaned_data.get('payment_method') or 'wallet'

        if computer is None or booking_date is None or start_hour is None or duration is None:
            return cleaned_data

        now = timezone.localtime()
        today = now.date()

        if booking_date < today:
            raise forms.ValidationError('Нельзя забронировать компьютер на прошедшую дату.')

        if booking_date == today and start_hour < now.hour:
            raise forms.ValidationError(
                f'Время {start_hour:02d}:00 на сегодня уже прошло. Выберите текущий или более поздний час.'
            )

        end_hour = start_hour + duration
        if end_hour > 24:
            max_available = 24 - start_hour
            raise forms.ValidationError(
                f'Сессия не может переходить через полночь в рамках одной заявки. '
                f'При старте в {start_hour:02d}:00 максимум на эти сутки — {max_available} ч. (до 24:00).'
            )

        if not computer.is_active:
            raise forms.ValidationError('Выбранный компьютер сейчас находится на техническом обслуживании.')

        if payment_method == 'subscription':
            cleaned_data['promo_code'] = ''
            if not cleaned_data.get('subscription_id'):
                raise forms.ValidationError('Выберите активный абонемент для оплаты.')

        conflicts = Booking.objects.filter(
            computer=computer,
            date=booking_date,
            status='active',
            start_hour__lt=end_hour,
            end_hour__gt=start_hour,
        ).order_by('start_hour')

        if conflicts.exists():
            busy_slots = ', '.join(f'{b.start_hour:02d}:00–{b.end_hour:02d}:00' for b in conflicts)
            raise forms.ValidationError(
                f'{computer} уже занят на {booking_date.strftime("%d.%m.%Y")} в интервалы: {busy_slots}. '
                f'Выберите другое время или соседний ПК.'
            )

        cleaned_data['end_hour'] = end_hour
        return cleaned_data
