from django.urls import path
from .views import CartView, CartMergeView

urlpatterns = [
    path('', CartView.as_view(), name='cart_detail'),
    path('items', CartView.as_view(), name='cart_items'),
    path('merge', CartMergeView.as_view(), name='cart_merge'),
]
