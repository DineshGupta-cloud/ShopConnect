from django.urls import path
from .views import OTPRequestView, OTPVerifyView, ShopRegistrationView

urlpatterns = [
    path("otp/request/", OTPRequestView.as_view(), name="otp-request"),
    path("otp/verify/", OTPVerifyView.as_view(), name="otp-verify"),
    path("shops/register/", ShopRegistrationView.as_view(), name="shop-register"),
]
