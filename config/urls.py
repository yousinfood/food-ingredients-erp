from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from apps.sales.views_customer_sync_webhook import customer_sync_webhook_api
from apps.inventory.views_product_sync_webhook import product_sync_webhook_api

admin.site.site_header = "食品原料 ERP 管理後台"
admin.site.site_title = "食品原料 ERP"
admin.site.index_title = "系統管理"

urlpatterns = [
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("api/sync/customer/", customer_sync_webhook_api, name="customer_sync_webhook_api"),
    path("api/sync/product/", product_sync_webhook_api, name="product_sync_webhook_api"),
    path("", include("apps.core.urls")),
    path("inventory/", include("apps.inventory.urls")),
    path("procurement/", include("apps.procurement.urls")),
    path("sales/", include("apps.sales.urls")),
    path("deliveries/", include("apps.deliveries.urls")),
    path("production/", include("apps.production.urls")),
]
