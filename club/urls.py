from django.urls import path
from . import views

app_name = 'club'

urlpatterns = [
    path('', views.index, name='index'),
    path('zones/', views.zone_list, name='zone_list'),
    path('register/', views.register, name='register'),
]
