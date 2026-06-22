from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "contracts"

router = DefaultRouter()
router.register("executions", views.ExecutionViewSet, basename="execution")

# Web (template) URLs
urlpatterns = [
    path("", views.asset_list_view, name="asset_list"),
    path("publish/", views.publish_view, name="publish"),
    path("executions/", views.execution_list_view, name="execution_list"),
]

# REST API URLs
api_urlpatterns = [
    path("assets", views.api_list_assets, name="api_assets"),
    path("contracts/validate", views.api_validate_contract, name="api_validate"),
    path("contracts/publish", views.api_publish_contract, name="api_publish"),
    path("", include(router.urls)),
]
