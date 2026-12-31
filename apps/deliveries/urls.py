from django.urls import path

from apps.deliveries import print_views, views

app_name = "deliveries"

urlpatterns = [
    path("", views.delivery_list, name="delivery_list"),
    path("pending/", views.pending_delivery_list, name="pending_delivery_list"),
    path("orders/reschedule/", views.reschedule_order, name="reschedule_order"),
    path("trips/create/", views.create_trip, name="create_trip"),
    path("trips/<int:trip_id>/", views.trip_detail, name="trip_detail"),
    path("trips/<int:trip_id>/add-order/", views.trip_add_order, name="trip_add_order"),
    path("trips/<int:trip_id>/reorder/", views.trip_reorder, name="trip_reorder"),
    path("trips/<int:trip_id>/print/route/", print_views.trip_print_route_sheet, name="trip_print_route"),
    path(
        "trips/<int:trip_id>/print/receipts/",
        print_views.trip_print_receipt_sheet,
        name="trip_print_receipts",
    ),
    path(
        "trips/<int:trip_id>/print/receipts/addon/",
        print_views.trip_print_receipt_addon,
        name="trip_print_receipts_addon",
    ),
]
