from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import NotificationViewSet

router = DefaultRouter()
router.register('logs', NotificationViewSet, basename='notification_logs')

urlpatterns = [
    path('', include(router.urls)),
]
