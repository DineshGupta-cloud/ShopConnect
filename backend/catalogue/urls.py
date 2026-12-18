from django.urls import path
from .views import (CustomerCatalogueView, ShopProductDetailView, ShopProductListCreateView,
                    ShopStockLedgerView, StockAdjustmentCreateView)

urlpatterns = [
    path("shops/me/products/", ShopProductListCreateView.as_view(), name="shop-products"),
    path("shops/me/products/<int:pk>/", ShopProductDetailView.as_view(), name="shop-product-detail"),
    path("shops/me/products/<int:pk>/stock-adjustments/", StockAdjustmentCreateView.as_view(), name="stock-adjustment-create"),
    path("shops/me/stock-ledger/", ShopStockLedgerView.as_view(), name="shop-stock-ledger"),
    path("catalogue/", CustomerCatalogueView.as_view(), name="customer-catalogue"),
]
