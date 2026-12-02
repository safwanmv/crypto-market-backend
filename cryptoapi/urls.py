from django.urls import path

from market import views

urlpatterns = [
    path('health', views.health, name='health'),
    path('coins', views.coins, name='coins'),
]
