from datetime import date, datetime
from decimal import Decimal
from django.db.models import Q
from django.utils import timezone
from .models import Booking


def sync_expired_bookings(user=None):
    now = timezone.localtime()
    today = now.date()
    current_hour = now.hour

    qs = Booking.objects.filter(status='active').filter(
        Q(date__lt=today) | Q(date=today, end_hour__lte=current_hour)
    )
    if user is not None and user.is_authenticated:
        qs = qs.filter(user=user)

    return qs.update(status='completed')


def calculate_booking_cost(zone, start_hour, end_hour=None, duration=None):
    if duration is None:
        if end_hour is None:
            return Decimal('0.00')
        duration = end_hour - start_hour if end_hour >= start_hour else (24 - start_hour) + end_hour

    if duration <= 0:
        return Decimal('0.00')

    total = Decimal('0.00')
    for offset in range(duration):
        hour = (start_hour + offset) % 24
        if hour >= 23 or hour < 7:
            total += zone.night_price_per_hour
        else:
            total += zone.price_per_hour
    return total.quantize(Decimal('0.01'))


def get_busy_pc_ids(booking_date, start_hour, end_hour, exclude_booking_id=None):
    if end_hour <= start_hour:
        return set()

    qs = Booking.objects.filter(
        date=booking_date,
        status='active',
        start_hour__lt=end_hour,
        end_hour__gt=start_hour,
    )
    if exclude_booking_id is not None:
        qs = qs.exclude(pk=exclude_booking_id)
    return set(qs.values_list('computer_id', flat=True))


def is_pc_available(computer, booking_date, start_hour, end_hour, exclude_booking_id=None):
    if not computer.is_active or end_hour <= start_hour:
        return False
    qs = Booking.objects.filter(
        computer=computer,
        date=booking_date,
        status='active',
        start_hour__lt=end_hour,
        end_hour__gt=start_hour,
    )
    if exclude_booking_id is not None:
        qs = qs.exclude(pk=exclude_booking_id)
    return not qs.exists()


def validate_and_apply_promo(code_str, base_price):
    cleaned_code = (code_str or '').strip()
    if not cleaned_code:
        return None, Decimal('0.00'), base_price, None

    promo_model = Booking._meta.get_field('promo_code').related_model
    promo = promo_model.objects.filter(code__iexact=cleaned_code).first()

    if not promo:
        return None, Decimal('0.00'), base_price, f'Промокод «{cleaned_code}» не найден.'

    if not getattr(promo, 'is_active', True):
        return None, Decimal('0.00'), base_price, f'Промокод «{promo.code}» больше не активен.'

    now = timezone.now()
    for expiry_attr in ('valid_until', 'expires_at', 'valid_to', 'end_date'):
        expiry = getattr(promo, expiry_attr, None)
        if expiry is not None:
            if isinstance(expiry, datetime):
                exp_dt = timezone.make_aware(expiry) if timezone.is_naive(expiry) else expiry
                if exp_dt < now:
                    return None, Decimal('0.00'), base_price, f'Срок действия промокода «{promo.code}» истёк.'
            elif isinstance(expiry, date) and expiry < timezone.localdate():
                return None, Decimal('0.00'), base_price, f'Срок действия промокода «{promo.code}» истёк.'
            break

    percent = getattr(promo, 'discount_percent', None)
    if percent is None:
        percent = getattr(promo, 'discount', 0)

    discount_amount = (base_price * Decimal(str(percent)) / Decimal('100')).quantize(Decimal('0.01'))
    final_price = max(Decimal('0.00'), (base_price - discount_amount).quantize(Decimal('0.01')))
    return promo, discount_amount, final_price, None
