from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from .views import UserRegisterView, UserProfileView, CustomTokenObtainPairView

urlpatterns = [
    path('register', UserRegisterView.as_view(), name='auth_register'),
    path('login', CustomTokenObtainPairView.as_view(), name='auth_login'),
    path('refresh', TokenRefreshView.as_view(), name='auth_refresh'),
    path('profile', UserProfileView.as_view(), name='auth_profile'),
]
