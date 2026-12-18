from django.urls import path
from .views import InviteCustomerView, MyShopView, PendingShopsView, ReviewShopView

urlpatterns = [
    path("shops/me/", MyShopView.as_view(), name="my-shop"),
    path("shops/me/invitations/", InviteCustomerView.as_view(), name="shop-invitations"),
    path("admin/shops/pending/", PendingShopsView.as_view(), name="pending-shops"),
    path("admin/shops/<int:pk>/review/", ReviewShopView.as_view(), name="review-shop"),
]
