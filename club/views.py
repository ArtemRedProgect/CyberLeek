from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Avg, Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .forms import BalanceTopUpForm, BookingForm, ProfileUpdateForm, RegisterForm, ReviewForm
from .models import Booking, Computer, News, Profile, Zone


def calculate_booking_cost(zone, start_hour, end_hour):
    total = Decimal('0.00')
    for hour in range(start_hour, end_hour):
        if hour >= 23 or hour < 7:
            total += zone.night_price_per_hour
        else:
            total += zone.price_per_hour
    return total.quantize(Decimal('0.01'))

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

@login_required
def booking_create(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    now = timezone.localtime()

    if request.method == 'POST':
        form = BookingForm(request.POST)
        if form.is_valid():
            computer = form.cleaned_data['computer']
            booking_date = form.cleaned_data['date']
            start_hour = form.cleaned_data['start_hour']
            end_hour = form.cleaned_data['end_hour']
            duration = form.cleaned_data['duration']

            total_price = calculate_booking_cost(computer.zone, start_hour, end_hour)
            cashback = (total_price * Decimal('0.05')).quantize(Decimal('0.01'))

            with transaction.atomic():
                locked_profile = Profile.objects.select_for_update().get(pk=profile.pk)

                has_conflict = Booking.objects.filter(
                    computer=computer,
                    date=booking_date,
                    status='active',
                    start_hour__lt=end_hour,
                    end_hour__gt=start_hour,
                ).exists()

                if has_conflict:
                    form.add_error(None, 'Пока вы оформляли заявку, этот слот уже заняли. Выберите другое время.')
                elif locked_profile.balance < total_price:
                    shortage = (total_price - locked_profile.balance).quantize(Decimal('0.01'))
                    form.add_error(
                        None,
                        f'Недостаточно средств на балансе. Стоимость сессии — {total_price} BYN, '
                        f'не хватает {shortage} BYN.'
                    )
                else:
                    locked_profile.balance = locked_profile.balance - total_price + cashback
                    locked_profile.total_hours += duration
                    locked_profile.save(update_fields=['balance', 'total_hours'])

                    booking = Booking.objects.create(
                        user=request.user,
                        computer=computer,
                        date=booking_date,
                        start_hour=start_hour,
                        end_hour=end_hour,
                        total_price=total_price,
                        cashback_earned=cashback,
                        status='active',
                    )
                    messages.success(
                        request,
                        f'Бронь #{booking.id} подтверждена! {computer} на {booking_date.strftime("%d.%m.%Y")} '
                        f'({start_hour:02d}:00–{end_hour:02d}:00). Списано {total_price} BYN, кэшбэк +{cashback} BYN.'
                    )
                    return redirect('club:profile')
    else:
        if now.hour >= 23:
            default_date = now.date() + timedelta(days=1)
            default_hour = 12
        else:
            default_date = now.date()
            default_hour = now.hour + 1

        initial_data = {
            'date': default_date,
            'start_hour': default_hour,
            'duration': 2,
        }

        zone_param = request.GET.get('zone', '').strip()
        if zone_param.isdigit():
            first_pc = Computer.objects.filter(zone_id=int(zone_param), is_active=True).first()
            if first_pc:
                initial_data['computer'] = first_pc

        form = BookingForm(initial=initial_data)

    zones = Zone.objects.order_by('price_per_hour')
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
        'upcoming_bookings': upcoming_bookings,
    })

@login_required
def profile_view(request):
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

    bookings = (
        request.user.bookings
        .select_related('computer', 'computer__zone', 'promo_code', 'subscription__plan')
        .order_by('-date', '-start_hour')
    )
    active_subscriptions = (
        request.user.subscriptions
        .select_related('plan', 'plan__zone')
        .filter(expires_at__gt=timezone.now(), remaining_hours__gt=0)
        .order_by('expires_at')
    )
    total_cashback = bookings.exclude(status='cancelled').aggregate(
        total=Sum('cashback_earned')
    )['total'] or Decimal('0.00')

    return render(request, 'club/profile.html', {
        'profile': profile,
        'topup_form': topup_form,
        'profile_form': profile_form,
        'bookings': bookings,
        'active_subscriptions': active_subscriptions,
        'total_cashback': total_cashback,
    })

@login_required
@require_POST
def cancel_booking(request, pk):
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
            booking.subscription.remaining_hours = F('remaining_hours') + hours_to_return
            booking.subscription.save(update_fields=['remaining_hours'])
        elif booking.total_price > 0:
            refund_amount = booking.total_price - booking.cashback_earned
            if refund_amount > 0:
                locked_profile.balance += refund_amount

        locked_profile.total_hours = max(0, locked_profile.total_hours - hours_to_return)
        locked_profile.save(update_fields=['balance', 'total_hours'])

    messages.success(request, f'Бронь #{booking.id} отменена, средства и часы возвращены.')
    return redirect('club:profile')
