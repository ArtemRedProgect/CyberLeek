from django.urls import path
from . import views

app_name = 'club'

urlpatterns = [
    path('', views.index, name='index'),
    path('zones/', views.zone_list, name='zone_list'),
    path('zones/<int:pk>/', views.zone_detail, name='zone_detail'),
    path('booking/', views.booking_create, name='booking_create'),
    path('news/', views.news_list, name='news_list'),
    path('news/<int:pk>/', views.news_detail, name='news_detail'),
    path('profile/', views.profile_view, name='profile'),
    path('bookings/<int:pk>/cancel/', views.cancel_booking, name='cancel_booking'),
    path('register/', views.register, name='register'),
]
