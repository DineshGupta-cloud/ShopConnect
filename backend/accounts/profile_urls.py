from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .profile_views import CurrentUserView

urlpatterns = [
    path("auth/me/", CurrentUserView.as_view(), name="current-user"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
]
