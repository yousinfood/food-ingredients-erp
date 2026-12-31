from django.urls import path

from apps.deliveries import print_views, views

app_name = "deliveries"

urlpatterns = [
    path("", views.delivery_list, name="delivery_list"),
    path("trips/create/", views.create_trip, name="create_trip"),
    path("trips/<int:trip_id>/", views.trip_detail, name="trip_detail"),
    path("trips/<int:trip_id>/print/route/", print_views.trip_print_route_sheet, name="trip_print_route"),
    path(
        "trips/<int:trip_id>/print/receipts/",
        print_views.trip_print_customer_receipts,
        name="trip_print_receipts",
    ),
]
