from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/", include("shops.urls")),
    path("api/v1/", include("catalogue.urls")),
    path("api/v1/", include("shopping.urls")),
    path("api/v1/", include("core.urls")),
]
