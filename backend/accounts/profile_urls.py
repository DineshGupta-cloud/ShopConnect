from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .auth_views import PasswordLoginView, SetPasswordView
from .profile_views import CurrentUserView

urlpatterns = [
    path("auth/me/", CurrentUserView.as_view(), name="current-user"),
    path("auth/password/login/", PasswordLoginView.as_view(), name="password-login"),
    path("auth/password/set/", SetPasswordView.as_view(), name="password-set"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
]
