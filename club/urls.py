from django.urls import path
from . import views

app_name = 'club'

urlpatterns = [
    path('', views.index, name='index'),
    path('register/', views.register, name='register'),
    path('zones/', views.zone_list, name='zone_list'),
    path('zones/<int:pk>/', views.zone_detail, name='zone_detail'),
    path('news/', views.news_list, name='news_list'),
    path('news/<int:pk>/', views.news_detail, name='news_detail'),
    path('booking/', views.booking_create, name='booking_create'),
    path('bookings/<int:pk>/edit/', views.booking_edit, name='booking_edit'),
    path('bookings/<int:pk>/cancel/', views.cancel_booking, name='cancel_booking'),
    path('subscriptions/', views.subscription_list, name='subscription_list'),
    path('subscriptions/<int:pk>/buy/', views.buy_subscription, name='buy_subscription'),
    path('profile/', views.profile_view, name='profile'),
]
