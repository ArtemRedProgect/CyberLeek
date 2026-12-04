from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import login
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.shortcuts import redirect, render
from .forms import RegisterForm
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

    if selected_zone.isdigit():
        zones = zones.filter(id=int(selected_zone))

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
        'max_price': max_price,
    })
