from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import login
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from .forms import RegisterForm, ReviewForm
from .models import News, Zone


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
