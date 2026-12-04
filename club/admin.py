from django.contrib import admin
from .models import (
    Booking,
    Computer,
    News,
    Profile,
    PromoCode,
    Review,
    SubscriptionPlan,
    UserSubscription,
    Zone,
)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'total_hours', 'phone')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ('name', 'price_per_hour', 'night_price_per_hour', 'cpu', 'gpu')
    search_fields = ('name', 'cpu', 'gpu', 'installed_games')


@admin.register(Computer)
class ComputerAdmin(admin.ModelAdmin):
    list_display = ('name', 'zone', 'room_name', 'is_active')
    list_filter = ('zone', 'is_active')
    search_fields = ('name', 'room_name')


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'zone', 'hours', 'duration_days', 'price')
    list_filter = ('zone', 'duration_days')


@admin.register(UserSubscription)
class UserSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan', 'remaining_hours', 'purchased_at', 'expires_at')
    list_filter = ('plan__zone',)
    search_fields = ('user__username',)


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_percent', 'valid_until', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code',)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'computer', 'date', 'start_hour', 'end_hour', 'total_price', 'status')
    list_filter = ('status', 'date', 'computer__zone')
    search_fields = ('user__username', 'computer__name')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('zone', 'user', 'rating', 'created_at')
    list_filter = ('zone', 'rating')


@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'created_at')
    search_fields = ('title', 'content')
