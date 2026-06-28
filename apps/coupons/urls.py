from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CouponViewSet, CouponApplyView

router = DefaultRouter()
router.register('coupons', CouponViewSet, basename='coupon')

urlpatterns = [
    path('apply', CouponApplyView.as_view(), name='coupon_apply'),
    path('', include(router.urls)),
]
