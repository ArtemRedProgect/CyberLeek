from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, F, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .forms import BalanceTopUpForm, BookingForm, ProfileUpdateForm, RegisterForm, ReviewForm
from .models import Booking, Computer, News, Profile, SubscriptionPlan, UserSubscription, Zone
from .services import (
    calculate_booking_cost,
    get_busy_pc_ids,
    is_pc_available,
    sync_expired_bookings,
    validate_and_apply_promo,
)


def _cashback_percent_for_hours(total_hours):
    if total_hours >= 100:
        return 15
    if total_hours >= 50:
        return 10
    if total_hours >= 20:
        return 7
    return 5


def register(request):
    if request.user.is_authenticated:
        return redirect('club:index')

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Добро пожаловать в CyberLeek 24/7, {user.username}!')
            return redirect('club:index')
    else:
        form = RegisterForm()

    return render(request, 'registration/register.html', {'form': form})


def index(request):
    zones = (
        Zone.objects
        .prefetch_related('computers')
        .annotate(
            active_pc_count=Count('computers', filter=Q(computers__is_active=True)),
            avg_rating=Avg('reviews__rating'),
        )
        .order_by('price_per_hour')
    )
    latest_news = News.objects.order_by('-created_at')[:3]

    return render(request, 'club/index.html', {
        'zones': zones,
        'latest_news': latest_news,
    })


def zone_list(request):
    zones = (
        Zone.objects
        .prefetch_related('computers')
        .annotate(
            active_pc_count=Count('computers', filter=Q(computers__is_active=True)),
            avg_rating=Avg('reviews__rating'),
        )
        .order_by('price_per_hour')
    )

    q = request.GET.get('q', '').strip()
    selected_zone = request.GET.get('zone', '').strip()
    max_price = request.GET.get('max_price', '').strip()

    if q:
        zones = zones.filter(
            Q(name__icontains=q)
            | Q(cpu__icontains=q)
            | Q(gpu__icontains=q)
            | Q(ram__icontains=q)
            | Q(monitor__icontains=q)
            | Q(peripherals__icontains=q)
            | Q(installed_games__icontains=q)
            | Q(description__icontains=q)
        )

    selected_zone_id = int(selected_zone) if selected_zone.isdigit() else None
    if selected_zone_id:
        zones = zones.filter(id=selected_zone_id)

    if max_price:
        try:
            price_limit = Decimal(max_price)
            if price_limit >= 0:
                zones = zones.filter(price_per_hour__lte=price_limit)
        except InvalidOperation:
            pass

    paginator = Paginator(zones, 6)
    page_obj = paginator.get_page(request.GET.get('page'))
    all_zones = Zone.objects.only('id', 'name').order_by('price_per_hour')

    return render(request, 'club/zone_list.html', {
        'page_obj': page_obj,
        'all_zones': all_zones,
        'q': q,
        'selected_zone': selected_zone,
        'selected_zone_id': selected_zone_id,
        'max_price': max_price,
    })


def zone_detail(request, pk):
    zone = get_object_or_404(Zone, pk=pk)
    computers = zone.computers.all()
    reviews = zone.reviews.select_related('user').order_by('-created_at')
    avg_rating = reviews.aggregate(Avg('rating'))['rating__avg']

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.error(request, 'Чтобы оставить отзыв, войдите в аккаунт.')
            return redirect('login')

        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.zone = zone
            review.save()
            messages.success(request, 'Спасибо! Ваш отзыв опубликован.')
            return redirect('club:zone_detail', pk=zone.pk)
    else:
        form = ReviewForm()

    return render(request, 'club/zone_detail.html', {
        'zone': zone,
        'computers': computers,
        'reviews': reviews,
        'avg_rating': avg_rating,
        'form': form,
    })


def news_list(request):
    news_qs = News.objects.order_by('-created_at')
    q = request.GET.get('q', '').strip()

    if q:
        news_qs = news_qs.filter(Q(title__icontains=q) | Q(content__icontains=q))

    paginator = Paginator(news_qs, 6)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'club/news_list.html', {
        'page_obj': page_obj,
        'q': q,
    })


def news_detail(request, pk):
    news_item = get_object_or_404(News, pk=pk)
    return render(request, 'club/news_detail.html', {
        'news_item': news_item,
    })


def _parse_slot_params(params, now, fallback_date=None, fallback_hour=None, fallback_duration=None):
    """Разбирает дату, час старта и длительность слота из GET или POST."""
    if fallback_date is not None and fallback_hour is not None and fallback_duration is not None:
        default_date = fallback_date
        default_hour = fallback_hour
        default_duration = fallback_duration
    elif now.hour >= 23:
        default_date = now.date() + timedelta(days=1)
        default_hour = 12
        default_duration = 2
    else:
        default_date = now.date()
        default_hour = now.hour + 1
        default_duration = 2

    raw_date = (params.get('date') or '').strip()
    try:
        slot_date = date.fromisoformat(raw_date) if raw_date else default_date
    except ValueError:
        slot_date = default_date

    raw_hour = (params.get('start_hour') or '').strip()
    start_hour = int(raw_hour) if raw_hour.isdigit() and 0 <= int(raw_hour) <= 23 else default_hour

    raw_duration = (params.get('duration') or '').strip()
    duration = int(raw_duration) if raw_duration.isdigit() and 1 <= int(raw_duration) <= 12 else default_duration

    if start_hour + duration > 24:
        duration = 24 - start_hour

    end_hour = start_hour + duration
    return slot_date, start_hour, duration, end_hour


@login_required
def booking_create(request):
    sync_expired_bookings()
    profile, _ = Profile.objects.get_or_create(user=request.user)
    now = timezone.localtime()

    active_subscriptions = list(
        request.user.subscriptions
        .select_related('plan', 'plan__zone')
        .filter(expires_at__gt=timezone.now(), remaining_hours__gt=0)
        .order_by('expires_at')
    )

    if request.method == 'POST':
        selected_date, selected_start_hour, selected_duration, selected_end_hour = _parse_slot_params(request.POST, now)
        selected_pc_id = int(request.POST['computer']) if request.POST.get('computer', '').isdigit() else None
        payment_method = request.POST.get('payment_method', 'wallet').strip()
        promo_code_input = request.POST.get('promo_code', '').strip()
        selected_subscription_id = (
            int(request.POST['subscription_id'])
            if request.POST.get('subscription_id', '').isdigit()
            else None
        )

        form = BookingForm(request.POST)
        if form.is_valid():
            computer = form.cleaned_data['computer']
            booking_date = form.cleaned_data['date']
            start_hour = form.cleaned_data['start_hour']
            end_hour = form.cleaned_data['end_hour']
            duration = form.cleaned_data['duration']

            if booking_date < now.date() or (booking_date == now.date() and start_hour <= now.hour):
                form.add_error(None, 'Нельзя забронировать время в прошлом. Выберите более поздний слот.')
            elif payment_method == 'subscription':
                if not selected_subscription_id:
                    form.add_error(None, 'Выберите абонемент для оплаты.')
                else:
                    with transaction.atomic():
                        locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
                        locked_sub = (
                            request.user.subscriptions
                            .select_for_update()
                            .select_related('plan', 'plan__zone')
                            .filter(pk=selected_subscription_id)
                            .first()
                        )

                        if not locked_sub or locked_sub.expires_at <= timezone.now():
                            form.add_error(None, 'Выбранный абонемент не найден или срок его действия истёк.')
                        elif locked_sub.plan.zone_id != computer.zone_id:
                            form.add_error(
                                None,
                                f'Этот абонемент действует только в зоне «{locked_sub.plan.zone.name}», '
                                f'а выбран ПК из зоны «{computer.zone.name}».'
                            )
                        elif locked_sub.remaining_hours < duration:
                            form.add_error(
                                None,
                                f'Недостаточно часов на абонементе: доступно {locked_sub.remaining_hours} ч., '
                                f'нужно {duration} ч.'
                            )
                        elif not is_pc_available(computer, booking_date, start_hour, end_hour):
                            form.add_error(None, 'Пока вы оформляли заявку, этот ПК уже заняли. Выберите другой.')
                        else:
                            locked_sub.remaining_hours -= duration
                            locked_sub.save(update_fields=['remaining_hours'])

                            locked_profile.total_hours += duration
                            locked_profile.save(update_fields=['total_hours'])

                            booking = Booking.objects.create(
                                user=request.user,
                                computer=computer,
                                date=booking_date,
                                start_hour=start_hour,
                                end_hour=end_hour,
                                total_price=Decimal('0.00'),
                                cashback_earned=Decimal('0.00'),
                                subscription=locked_sub,
                                status='active',
                            )
                            messages.success(
                                request,
                                f'Бронь #{booking.id} подтверждена по абонементу «{locked_sub.plan.name}»! '
                                f'{computer} на {booking_date.strftime("%d.%m.%Y")} '
                                f'({start_hour:02d}:00–{end_hour:02d}:00). Списано {duration} ч.'
                            )
                            return redirect('club:profile')
            else:
                base_price = calculate_booking_cost(computer.zone, start_hour, end_hour, duration=duration)
                promo_obj, discount_amount, final_price, promo_error = validate_and_apply_promo(
                    promo_code_input, base_price
                )

                if promo_error:
                    form.add_error(None, promo_error)
                else:
                    with transaction.atomic():
                        locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
                        cashback_percent = locked_profile.cashback_percent
                        cashback = (final_price * Decimal(str(cashback_percent)) / Decimal('100')).quantize(
                            Decimal('0.01')
                        )

                        if not is_pc_available(computer, booking_date, start_hour, end_hour):
                            form.add_error(None, 'Пока вы оформляли заявку, этот слот уже заняли. Выберите другой ПК.')
                        elif locked_profile.balance < final_price:
                            shortage = (final_price - locked_profile.balance).quantize(Decimal('0.01'))
                            form.add_error(
                                None,
                                f'Недостаточно средств на балансе. К оплате — {final_price} BYN, '
                                f'не хватает {shortage} BYN.'
                            )
                        else:
                            locked_profile.balance = locked_profile.balance - final_price + cashback
                            locked_profile.total_hours += duration
                            locked_profile.save(update_fields=['balance', 'total_hours'])

                            booking = Booking.objects.create(
                                user=request.user,
                                computer=computer,
                                date=booking_date,
                                start_hour=start_hour,
                                end_hour=end_hour,
                                total_price=final_price,
                                cashback_earned=cashback,
                                promo_code=promo_obj,
                                status='active',
                            )
                            promo_note = f' (скидка -{discount_amount} BYN по {promo_obj.code})' if promo_obj else ''
                            messages.success(
                                request,
                                f'Бронь #{booking.id} подтверждена! {computer} на {booking_date.strftime("%d.%m.%Y")} '
                                f'({start_hour:02d}:00–{end_hour:02d}:00). Списано {final_price} BYN{promo_note}, '
                                f'кэшбэк +{cashback} BYN ({cashback_percent}%).'
                            )
                            return redirect('club:profile')
    else:
        selected_date, selected_start_hour, selected_duration, selected_end_hour = _parse_slot_params(request.GET, now)
        payment_method = 'wallet'
        promo_code_input = ''
        selected_subscription_id = active_subscriptions[0].id if active_subscriptions else None
        selected_pc_id = None

        busy_ids_for_init = get_busy_pc_ids(selected_date, selected_start_hour, selected_end_hour)
        zone_param = request.GET.get('zone', '').strip()
        if zone_param.isdigit():
            first_free_pc = (
                Computer.objects
                .filter(zone_id=int(zone_param), is_active=True)
                .exclude(id__in=busy_ids_for_init)
                .first()
            )
            if first_free_pc:
                selected_pc_id = first_free_pc.id

        initial_data = {
            'date': selected_date,
            'start_hour': selected_start_hour,
            'duration': selected_duration,
        }
        if selected_pc_id:
            initial_data['computer'] = selected_pc_id

        form = BookingForm(initial=initial_data)

    busy_pc_ids = get_busy_pc_ids(selected_date, selected_start_hour, selected_end_hour)
    zones = (
        Zone.objects
        .prefetch_related(Prefetch('computers', queryset=Computer.objects.order_by('id')))
        .order_by('price_per_hour')
    )
    upcoming_bookings = (
        Booking.objects
        .filter(date__gte=now.date(), status='active')
        .select_related('computer', 'computer__zone')
        .order_by('date', 'start_hour')[:12]
    )

    return render(request, 'club/booking_form.html', {
        'form': form,
        'profile': profile,
        'zones': zones,
        'busy_pc_ids': busy_pc_ids,
        'active_subscriptions': active_subscriptions,
        'selected_date': selected_date,
        'selected_start_hour': selected_start_hour,
        'selected_duration': selected_duration,
        'selected_end_hour': selected_end_hour,
        'selected_pc_id': selected_pc_id,
        'payment_method': payment_method,
        'promo_code_input': promo_code_input,
        'selected_subscription_id': selected_subscription_id,
        'hour_choices': list(range(24)),
        'duration_choices': list(range(1, 13)),
        'upcoming_bookings': upcoming_bookings,
    })


@login_required
def booking_edit(request, pk):
    sync_expired_bookings(user=request.user)
    booking = get_object_or_404(
        Booking.objects.select_related('computer', 'computer__zone', 'promo_code', 'subscription__plan__zone'),
        pk=pk,
        user=request.user,
    )

    if booking.status != 'active':
        messages.warning(request, 'Переносить можно только активную бронь.')
        return redirect('club:profile')

    profile, _ = Profile.objects.get_or_create(user=request.user)
    now = timezone.localtime()
    old_duration = booking.end_hour - booking.start_hour
    base_cashback_percent = _cashback_percent_for_hours(max(0, profile.total_hours - old_duration))

    if request.method == 'POST':
        selected_date, selected_start_hour, selected_duration, selected_end_hour = _parse_slot_params(
            request.POST,
            now,
            fallback_date=booking.date,
            fallback_hour=booking.start_hour,
            fallback_duration=old_duration,
        )
        selected_pc_id = int(request.POST['computer']) if request.POST.get('computer', '').isdigit() else None

        form = BookingForm(request.POST, exclude_booking_id=booking.pk)
        if form.is_valid():
            computer = form.cleaned_data['computer']
            booking_date = form.cleaned_data['date']
            start_hour = form.cleaned_data['start_hour']
            end_hour = form.cleaned_data['end_hour']
            duration = form.cleaned_data['duration']

            if booking_date < now.date() or (booking_date == now.date() and start_hour <= now.hour):
                form.add_error(None, 'Нельзя перенести бронь на прошедшее время. Выберите более поздний слот.')
            elif (
                computer.id == booking.computer_id
                and booking_date == booking.date
                and start_hour == booking.start_hour
                and end_hour == booking.end_hour
            ):
                messages.info(request, 'Параметры брони не изменились.')
                return redirect('club:profile')
            elif booking.subscription_id:
                hours_diff = duration - old_duration
                with transaction.atomic():
                    locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
                    locked_sub = (
                        UserSubscription.objects
                        .select_for_update()
                        .select_related('plan', 'plan__zone')
                        .get(pk=booking.subscription_id)
                    )

                    if locked_sub.plan.zone_id != computer.zone_id:
                        form.add_error(
                            None,
                            f'Эта бронь оплачена абонементом для зоны «{locked_sub.plan.zone.name}», '
                            f'перенос в зону «{computer.zone.name}» невозможен.'
                        )
                    elif hours_diff > 0 and locked_sub.expires_at <= timezone.now():
                        form.add_error(None, 'Срок действия абонемента истёк — увеличить длительность нельзя.')
                    elif hours_diff > 0 and locked_sub.remaining_hours < hours_diff:
                        form.add_error(
                            None,
                            f'Недостаточно часов на абонементе для продления: нужно ещё {hours_diff} ч., '
                            f'доступно {locked_sub.remaining_hours} ч.'
                        )
                    elif not is_pc_available(computer, booking_date, start_hour, end_hour, exclude_booking_id=booking.pk):
                        form.add_error(None, 'Выбранный слот уже занят другим игроком. Выберите другой ПК или время.')
                    else:
                        locked_sub.remaining_hours -= hours_diff
                        locked_sub.save(update_fields=['remaining_hours'])

                        locked_profile.total_hours = max(0, locked_profile.total_hours + hours_diff)
                        locked_profile.save(update_fields=['total_hours'])

                        booking.computer = computer
                        booking.date = booking_date
                        booking.start_hour = start_hour
                        booking.end_hour = end_hour
                        booking.save(update_fields=['computer', 'date', 'start_hour', 'end_hour'])

                        if hours_diff > 0:
                            hours_note = f' Дополнительно списано {hours_diff} ч. с абонемента.'
                        elif hours_diff < 0:
                            hours_note = f' На абонемент возвращено {abs(hours_diff)} ч.'
                        else:
                            hours_note = ' Баланс часов абонемента не изменился.'

                        messages.success(
                            request,
                            f'Бронь #{booking.id} перенесена на {booking_date.strftime("%d.%m.%Y")} '
                            f'({start_hour:02d}:00–{end_hour:02d}:00), {computer}.{hours_note}'
                        )
                        return redirect('club:profile')
            else:
                new_base_price = calculate_booking_cost(computer.zone, start_hour, end_hour, duration=duration)
                if booking.promo_code:
                    percent = getattr(booking.promo_code, 'discount_percent', 0)
                    discount_amount = (new_base_price * Decimal(str(percent)) / Decimal('100')).quantize(Decimal('0.01'))
                    new_final_price = max(Decimal('0.00'), (new_base_price - discount_amount).quantize(Decimal('0.01')))
                else:
                    new_final_price = new_base_price

                with transaction.atomic():
                    locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
                    cashback_percent = _cashback_percent_for_hours(max(0, locked_profile.total_hours - old_duration))
                    new_cashback = (new_final_price * Decimal(str(cashback_percent)) / Decimal('100')).quantize(
                        Decimal('0.01')
                    )
                    old_net = booking.total_price - booking.cashback_earned
                    new_net = new_final_price - new_cashback
                    net_diff = (new_net - old_net).quantize(Decimal('0.01'))

                    if not is_pc_available(computer, booking_date, start_hour, end_hour, exclude_booking_id=booking.pk):
                        form.add_error(None, 'Выбранный слот уже занят другим игроком. Выберите другой ПК или время.')
                    elif net_diff > 0 and locked_profile.balance < net_diff:
                        shortage = (net_diff - locked_profile.balance).quantize(Decimal('0.01'))
                        form.add_error(
                            None,
                            f'Недостаточно средств на балансе для доплаты: требуется {net_diff} BYN, '
                            f'не хватает {shortage} BYN.'
                        )
                    else:
                        locked_profile.balance -= net_diff
                        locked_profile.total_hours = max(0, locked_profile.total_hours + (duration - old_duration))
                        locked_profile.save(update_fields=['balance', 'total_hours'])

                        booking.computer = computer
                        booking.date = booking_date
                        booking.start_hour = start_hour
                        booking.end_hour = end_hour
                        booking.total_price = new_final_price
                        booking.cashback_earned = new_cashback
                        booking.save(
                            update_fields=['computer', 'date', 'start_hour', 'end_hour', 'total_price', 'cashback_earned']
                        )

                        if net_diff > 0:
                            money_note = f' Доплата с учётом кэшбэка {cashback_percent}%: {net_diff} BYN.'
                        elif net_diff < 0:
                            money_note = f' Разница {abs(net_diff)} BYN возвращена на баланс.'
                        else:
                            money_note = ' Стоимость не изменилась.'

                        messages.success(
                            request,
                            f'Бронь #{booking.id} перенесена на {booking_date.strftime("%d.%m.%Y")} '
                            f'({start_hour:02d}:00–{end_hour:02d}:00), {computer}.{money_note}'
                        )
                        return redirect('club:profile')
    else:
        selected_date, selected_start_hour, selected_duration, selected_end_hour = _parse_slot_params(
            request.GET,
            now,
            fallback_date=booking.date,
            fallback_hour=booking.start_hour,
            fallback_duration=old_duration,
        )
        busy_ids_for_init = get_busy_pc_ids(
            selected_date, selected_start_hour, selected_end_hour, exclude_booking_id=booking.pk
        )
        selected_pc_id = (
            booking.computer_id
            if booking.computer.is_active and booking.computer_id not in busy_ids_for_init
            else None
        )

        initial_data = {
            'date': selected_date,
            'start_hour': selected_start_hour,
            'duration': selected_duration,
        }
        if selected_pc_id:
            initial_data['computer'] = selected_pc_id

        form = BookingForm(initial=initial_data, exclude_booking_id=booking.pk)

    busy_pc_ids = get_busy_pc_ids(
        selected_date, selected_start_hour, selected_end_hour, exclude_booking_id=booking.pk
    )
    zones = (
        Zone.objects
        .prefetch_related(Prefetch('computers', queryset=Computer.objects.order_by('id')))
        .order_by('price_per_hour')
    )

    return render(request, 'club/booking_edit.html', {
        'booking': booking,
        'form': form,
        'profile': profile,
        'zones': zones,
        'busy_pc_ids': busy_pc_ids,
        'selected_date': selected_date,
        'selected_start_hour': selected_start_hour,
        'selected_duration': selected_duration,
        'selected_end_hour': selected_end_hour,
        'selected_pc_id': selected_pc_id,
        'old_duration': old_duration,
        'base_cashback_percent': base_cashback_percent,
    })


@login_required
def profile_view(request):
    sync_expired_bookings(user=request.user)
    profile, _ = Profile.objects.get_or_create(user=request.user)
    topup_form = BalanceTopUpForm()
    profile_form = ProfileUpdateForm(instance=profile)

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'topup':
            topup_form = BalanceTopUpForm(request.POST)
            if topup_form.is_valid():
                amount = topup_form.cleaned_data['amount']
                with transaction.atomic():
                    Profile.objects.filter(pk=profile.pk).update(balance=F('balance') + amount)
                messages.success(request, f'Баланс успешно пополнен на {amount:.2f} BYN.')
                return redirect('club:profile')

        elif action == 'update_profile':
            profile_form = ProfileUpdateForm(request.POST, instance=profile)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Контактные данные профиля обновлены.')
                return redirect('club:profile')

    bookings_qs = (
        request.user.bookings
        .select_related('computer', 'computer__zone', 'promo_code', 'subscription__plan')
        .order_by('-date', '-start_hour')
    )
    paginator = Paginator(bookings_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    active_subscriptions = (
        request.user.subscriptions
        .select_related('plan', 'plan__zone')
        .filter(expires_at__gt=timezone.now(), remaining_hours__gt=0)
        .order_by('expires_at')
    )
    total_cashback = bookings_qs.exclude(status='cancelled').aggregate(
        total=Sum('cashback_earned')
    )['total'] or Decimal('0.00')

    return render(request, 'club/profile.html', {
        'profile': profile,
        'topup_form': topup_form,
        'profile_form': profile_form,
        'page_obj': page_obj,
        'bookings_count': bookings_qs.count(),
        'active_subscriptions': active_subscriptions,
        'total_cashback': total_cashback,
    })


@login_required
@require_POST
def cancel_booking(request, pk):
    sync_expired_bookings(user=request.user)
    booking = get_object_or_404(Booking, pk=pk, user=request.user)

    if booking.status != 'active':
        messages.warning(request, 'Эту бронь уже нельзя отменить.')
        return redirect('club:profile')

    hours_to_return = booking.end_hour - booking.start_hour
    with transaction.atomic():
        booking.status = 'cancelled'
        booking.save(update_fields=['status'])
        locked_profile = Profile.objects.select_for_update().get(user=request.user)
        if booking.subscription_id:
            UserSubscription.objects.filter(pk=booking.subscription_id).update(
                remaining_hours=F('remaining_hours') + hours_to_return
            )
        elif booking.total_price > 0:
            refund_amount = booking.total_price - booking.cashback_earned
            if refund_amount > 0:
                locked_profile.balance += refund_amount

        locked_profile.total_hours = max(0, locked_profile.total_hours - hours_to_return)
        locked_profile.save(update_fields=['balance', 'total_hours'])

    messages.success(request, f'Бронь #{booking.id} отменена, средства и часы возвращены.')
    return redirect('club:profile')


def subscription_list(request):
    plans = (
        SubscriptionPlan.objects
        .select_related('zone')
        .order_by('zone__price_per_hour', 'price')
    )
    zone_filter = request.GET.get('zone', '').strip()
    selected_zone_id = int(zone_filter) if zone_filter.isdigit() else None
    if selected_zone_id:
        plans = plans.filter(zone_id=selected_zone_id)

    all_zones = Zone.objects.only('id', 'name').order_by('price_per_hour')
    active_subscriptions = []
    if request.user.is_authenticated:
        active_subscriptions = (
            request.user.subscriptions
            .select_related('plan', 'plan__zone')
            .filter(expires_at__gt=timezone.now(), remaining_hours__gt=0)
            .order_by('expires_at')
        )

    return render(request, 'club/subscription_list.html', {
        'plans': plans,
        'all_zones': all_zones,
        'selected_zone_id': selected_zone_id,
        'active_subscriptions': active_subscriptions,
    })


@login_required
@require_POST
def buy_subscription(request, pk):
    plan = get_object_or_404(SubscriptionPlan.objects.select_related('zone'), pk=pk)
    profile, _ = Profile.objects.get_or_create(user=request.user)

    with transaction.atomic():
        locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)
        if locked_profile.balance < plan.price:
            shortage = (plan.price - locked_profile.balance).quantize(Decimal('0.01'))
            messages.error(
                request,
                f'Недостаточно средств для покупки «{plan.name}». '
                f'Стоимость — {plan.price} BYN, не хватает {shortage} BYN.'
            )
            return redirect('club:subscription_list')

        locked_profile.balance -= plan.price
        locked_profile.save(update_fields=['balance'])

        expires_at = timezone.now() + timedelta(days=plan.duration_days)
        UserSubscription.objects.create(
            user=request.user,
            plan=plan,
            remaining_hours=plan.hours,
            expires_at=expires_at,
        )

    messages.success(
        request,
        f'Абонемент «{plan.name}» ({plan.hours} ч для зоны «{plan.zone.name}») успешно приобретён! '
        f'Действует до {timezone.localtime(expires_at).strftime("%d.%m.%Y %H:%M")}.'
    )
    return redirect('club:profile')
