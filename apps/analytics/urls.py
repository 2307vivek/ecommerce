from django.urls import path
from .views import TrendingProductsView

urlpatterns = [
    path('trending', TrendingProductsView.as_view(), name='analytics_trending'),
]
