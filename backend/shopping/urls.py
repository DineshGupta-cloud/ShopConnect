from django.urls import path

from .views import (
    CustomerOrderDetailView, CustomerOrderListView, ShopOrderListView,
    ShopOrderDecisionView, CustomerOrderCancelView, CustomerOrderAmendmentCreateView,
    ShopOrderAmendmentDecisionView, ShopOrderShortageResolutionView, ShopOrderStartProcessingView,
    ShoppingListDetailView, ShoppingListItemCreateView, ShoppingListItemDetailView,
    ShoppingListListCreateView, SubmitShoppingListView,\n    ShopOrderMarkPackedView, CustomerPaymentCreateView, ShopPaymentDecisionView,\n    ShopOrderHandoverView, CustomerParcelReceivedView, ShopOrderCompleteView,
    ShopOrderMarkPackedView, CustomerPaymentCreateView, ShopPaymentDecisionView,
    ShopOrderHandoverView, CustomerParcelReceivedView, ShopOrderCompleteView,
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
    path("shops/me/orders/<int:pk>/decision/", ShopOrderDecisionView.as_view(), name="shop-order-decision"),
    path("shops/me/orders/<int:pk>/amendments/<int:amendment_id>/decision/", ShopOrderAmendmentDecisionView.as_view(), name="shop-order-amendment-decision"),
    path("shops/me/orders/<int:pk>/shortages/resolve/", ShopOrderShortageResolutionView.as_view(), name="shop-order-shortage-resolution"),
    path("shops/me/orders/<int:pk>/start-processing/", ShopOrderStartProcessingView.as_view(), name="shop-order-start-processing"),
    path("orders/<int:pk>/cancel/", CustomerOrderCancelView.as_view(), name="customer-order-cancel"),
    path("orders/<int:pk>/amendments/", CustomerOrderAmendmentCreateView.as_view(), name="customer-order-amendment-create"),
    path("shops/me/orders/<int:pk>/decision/", ShopOrderDecisionView.as_view(), name="shop-order-decision"),
    path("shops/me/orders/<int:pk>/amendments/<int:amendment_id>/decision/", ShopOrderAmendmentDecisionView.as_view(), name="shop-order-amendment-decision"),
    path("shops/me/orders/<int:pk>/shortages/resolve/", ShopOrderShortageResolutionView.as_view(), name="shop-order-shortage-resolution"),
    path("shops/me/orders/<int:pk>/start-processing/", ShopOrderStartProcessingView.as_view(), name="shop-order-start-processing"),
    path("orders/<int:pk>/cancel/", CustomerOrderCancelView.as_view(), name="customer-order-cancel"),
    path("orders/<int:pk>/amendments/", CustomerOrderAmendmentCreateView.as_view(), name="customer-order-amendment-create"),
]
