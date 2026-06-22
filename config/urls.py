"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

from contracts.urls import api_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include((api_urlpatterns, "contracts-api"))),
    path("", include("contracts.urls")),
]
