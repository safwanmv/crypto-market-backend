from django.urls import path

from market import views

urlpatterns = [
    path('health', views.health, name='health'),
    path('coins', views.coins, name='coins'),
    path('coins/<str:symbol>/chart', views.coin_chart, name='coin_chart'),
    path('stats', views.stats, name='stats'),
]
