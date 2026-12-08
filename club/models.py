from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, verbose_name='Пользователь')
    balance = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name='Баланс (BYN)')
    total_hours = models.PositiveIntegerField(default=0, verbose_name='Отыграно часов')
    phone = models.CharField(max_length=20, blank=True, verbose_name='Телефон')

    class Meta:
        verbose_name = 'Профиль игрока'
        verbose_name_plural = 'Профили игроков'

    def __str__(self):
        return f'Профиль {self.user.username} ({self.balance} BYN)'

    @property
    def rank_name(self):
        if self.total_hours >= 100:
            return 'Киберспортсмен'
        if self.total_hours >= 50:
            return 'Профи'
        if self.total_hours >= 20:
            return 'Игрок'
        return 'Новичок'

    @property
    def cashback_percent(self):
        if self.total_hours >= 100:
            return 15
        if self.total_hours >= 50:
            return 10
        if self.total_hours >= 20:
            return 7
        return 5

    @property
    def next_rank_name(self):
        if self.total_hours >= 100:
            return None
        if self.total_hours >= 50:
            return 'Киберспортсмен'
        if self.total_hours >= 20:
            return 'Профи'
        return 'Игрок'

    @property
    def hours_to_next_rank(self):
        if self.total_hours >= 100:
            return 0
        if self.total_hours >= 50:
            return 100 - self.total_hours
        if self.total_hours >= 20:
            return 50 - self.total_hours
        return 20 - self.total_hours

    @property
    def rank_progress_percent(self):
        if self.total_hours >= 100:
            return 100
        if self.total_hours >= 50:
            return int((self.total_hours - 50) / 50 * 100)
        if self.total_hours >= 20:
            return int((self.total_hours - 20) / 30 * 100)
        return int(self.total_hours / 20 * 100)


class Zone(models.Model):
    name = models.CharField(max_length=100, verbose_name='Название зоны')
    price_per_hour = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='Дневной тариф (BYN/ч)')
    night_price_per_hour = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='Ночной тариф (BYN/ч)')
    cpu = models.CharField(max_length=100, verbose_name='Процессор')
    gpu = models.CharField(max_length=100, verbose_name='Видеокарта')
    ram = models.CharField(max_length=50, verbose_name='Оперативная память')
    monitor = models.CharField(max_length=100, verbose_name='Монитор')
    peripherals = models.TextField(verbose_name='Периферия и оснащение')
    installed_games = models.TextField(verbose_name='Установленные игры')
    description = models.TextField(verbose_name='Описание зоны')
    image = models.ImageField(upload_to='zones/', blank=True, null=True, verbose_name='Фотография зоны')

    class Meta:
        verbose_name = 'Игровая зона'
        verbose_name_plural = 'Игровые зоны'

    def __str__(self):
        return self.name


class Computer(models.Model):
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name='computers', verbose_name='Игровая зона')
    name = models.CharField(max_length=50, verbose_name='Номер / название ПК')
    room_name = models.CharField(max_length=100, blank=True, null=True, verbose_name='Название комнаты')
    is_active = models.BooleanField(default=True, verbose_name='Исправен и доступен')

    class Meta:
        verbose_name = 'Компьютер'
        verbose_name_plural = 'Компьютеры'
        ordering = ['zone', 'id']

    def __str__(self):
        if self.room_name:
            return f'{self.zone.name} — {self.room_name} ({self.name})'
        return f'{self.zone.name} — {self.name}'


class SubscriptionPlan(models.Model):
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, verbose_name='Зона действия')
    name = models.CharField(max_length=100, verbose_name='Название абонемента')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена (BYN)')
    hours = models.PositiveIntegerField(verbose_name='Количество часов')
    duration_days = models.PositiveIntegerField(verbose_name='Срок действия (дней)')

    class Meta:
        verbose_name = 'Пакет абонемента'
        verbose_name_plural = 'Пакеты абонементов'

    def __str__(self):
        return f'{self.name} ({self.hours} ч — {self.price} BYN)'


class UserSubscription(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscriptions', verbose_name='Владелец')
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, verbose_name='Тарифный план')
    remaining_hours = models.PositiveIntegerField(verbose_name='Остаток часов')
    purchased_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата покупки')
    expires_at = models.DateTimeField(verbose_name='Действует до')

    class Meta:
        verbose_name = 'Купленный абонемент'
        verbose_name_plural = 'Купленные абонементы'

    def __str__(self):
        return f'{self.user.username}: {self.plan.name} (остаток {self.remaining_hours} ч)'


class PromoCode(models.Model):
    code = models.CharField(max_length=30, unique=True, verbose_name='Промокод')
    discount_percent = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(90)],
        verbose_name='Процент скидки'
    )
    valid_until = models.DateField(verbose_name='Действует до')
    is_active = models.BooleanField(default=True, verbose_name='Активен')

    class Meta:
        verbose_name = 'Промокод'
        verbose_name_plural = 'Промокоды'

    def __str__(self):
        return f'{self.code} (-{self.discount_percent}%)'


class Booking(models.Model):
    STATUS_CHOICES = [
        ('active', 'Активна'),
        ('completed', 'Завершена'),
        ('cancelled', 'Отменена'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='bookings', verbose_name='Игрок')
    computer = models.ForeignKey(Computer, on_delete=models.CASCADE, related_name='bookings', verbose_name='Компьютер')
    date = models.DateField(verbose_name='Дата сессии')
    start_hour = models.IntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(23)],
        verbose_name='Час начала'
    )
    end_hour = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(24)],
        verbose_name='Час окончания'
    )
    total_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name='Итоговая сумма')
    cashback_earned = models.DecimalField(max_digits=8, decimal_places=2, default=0.00, verbose_name='Начисленный кэшбэк')
    promo_code = models.ForeignKey(
        PromoCode, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Промокод'
    )
    subscription = models.ForeignKey(
        UserSubscription, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='Использованный абонемент'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active', verbose_name='Статус')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создана')

    class Meta:
        verbose_name = 'Бронирование'
        verbose_name_plural = 'Бронирования'
        ordering = ['-date', '-start_hour']

    def __str__(self):
        return f'Бронь #{self.id} ({self.user.username} — {self.computer.name}, {self.date})'


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name='Автор')
    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name='reviews', verbose_name='Зона')
    rating = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        verbose_name='Оценка'
    )
    text = models.TextField(verbose_name='Текст отзыва')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата публикации')

    class Meta:
        verbose_name = 'Отзыв'
        verbose_name_plural = 'Отзывы'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.zone.name} ({self.rating}/5) — {self.user.username}'


class News(models.Model):
    title = models.CharField(max_length=200, verbose_name='Заголовок')
    content = models.TextField(verbose_name='Содержание')
    image = models.ImageField(upload_to='news/', blank=True, null=True, verbose_name='Обложка')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата публикации')

    class Meta:
        verbose_name = 'Новость'
        verbose_name_plural = 'Новости и акции'
        ordering = ['-created_at']

    def __str__(self):
        return self.title
