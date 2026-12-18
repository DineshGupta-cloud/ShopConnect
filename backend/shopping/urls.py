from django.urls import path

from .views import (
    CustomerOrderDetailView, CustomerOrderListView, ShopOrderListView,
    ShoppingListDetailView, ShoppingListItemCreateView, ShoppingListItemDetailView,
    ShoppingListListCreateView, SubmitShoppingListView,
)

urlpatterns = [
    path("shopping-lists/", ShoppingListListCreateView.as_view(), name="shopping-list-list-create"),
    path("shopping-lists/<int:pk>/", ShoppingListDetailView.as_view(), name="shopping-list-detail"),
    path("shopping-lists/<int:pk>/items/", ShoppingListItemCreateView.as_view(), name="shopping-list-item-create"),
    path("shopping-lists/<int:list_pk>/items/<int:item_pk>/", ShoppingListItemDetailView.as_view(), name="shopping-list-item-detail"),
    path("shopping-lists/<int:pk>/submit/", SubmitShoppingListView.as_view(), name="shopping-list-submit"),
    path("orders/", CustomerOrderListView.as_view(), name="customer-order-list"),
    path("orders/<int:pk>/", CustomerOrderDetailView.as_view(), name="customer-order-detail"),
    path("shops/me/orders/", ShopOrderListView.as_view(), name="shop-order-list"),
]
