from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.deliveries.models import DeliveryTrip, DeliveryTripOrder
from apps.sales.models import SalesOrder
from apps.deliveries.print_helpers import trip_grand_total
from apps.deliveries.services import (
    TripCreationError,
    add_order_to_trip,
    attach_delivery_order_display,
    create_delivery_trip,
    orders_for_delivery_date,
    parse_delivery_date,
    pending_delivery_orders,
    postpone_sales_orders,
    reorder_trip_orders,
    reschedule_sales_order,
    shift_delivery_date,
    trip_detail_context,
)


@require_GET
def delivery_list(request):
    selected_date = parse_delivery_date(request.GET.get("date"))
    orders = list(orders_for_delivery_date(selected_date))
    for order in orders:
        attach_delivery_order_display(order)

    return render(
        request,
        "deliveries/delivery_list.html",
        {
            "selected_date": selected_date,
            "prev_date": shift_delivery_date(selected_date, -1),
            "next_date": shift_delivery_date(selected_date, 1),
            "orders": orders,
        },
    )


@require_http_methods(["GET", "POST"])
def create_trip(request):
    if request.method == "GET":
        return redirect("deliveries:delivery_list")

    selected_date = parse_delivery_date(request.POST.get("trip_date"))
    raw_ids = request.POST.getlist("order_ids")
    try:
        order_ids = [int(pk) for pk in raw_ids]
    except (TypeError, ValueError):
        messages.error(request, "訂單選擇無效，請重新操作")
        return redirect("deliveries:delivery_list")

    if not order_ids:
        messages.error(request, "請至少選擇一張訂單")
        return redirect(f"{reverse('deliveries:delivery_list')}?date={selected_date.isoformat()}")

    page_orders = orders_for_delivery_date(selected_date)
    page_order_ids = {order.pk for order in page_orders}
    selected_set = set(order_ids)
    if not selected_set.issubset(page_order_ids):
        messages.error(request, "部分訂單已不在清單中，請重新整理後再試")
        return redirect(f"{reverse('deliveries:delivery_list')}?date={selected_date.isoformat()}")

    ordered_ids: list[int] = []
    seen: set[int] = set()
    for raw in raw_ids:
        pk = int(raw)
        if pk not in page_order_ids or pk in seen:
            continue
        seen.add(pk)
        ordered_ids.append(pk)
    if not ordered_ids:
        messages.error(request, "請至少選擇一張訂單")
        return redirect(f"{reverse('deliveries:delivery_list')}?date={selected_date.isoformat()}")

    postpone_raw = request.POST.getlist("postpone_order_ids")
    postpone_days = request.POST.get("postpone_days", "").strip()
    if postpone_raw and postpone_days in ("1", "2"):
        try:
            postpone_ids = [int(x) for x in postpone_raw]
        except ValueError:
            postpone_ids = []
        if postpone_ids:
            postpone_sales_orders(
                postpone_ids,
                base_date=selected_date,
                days=int(postpone_days),
            )

    try:
        trip = create_delivery_trip(ordered_ids, trip_date=selected_date)
    except TripCreationError as exc:
        messages.error(request, str(exc))
        return redirect(f"{reverse('deliveries:delivery_list')}?date={selected_date.isoformat()}")

    return redirect("deliveries:trip_detail", trip_id=trip.pk)


@require_GET
def trip_detail(request, trip_id):
    trip = get_object_or_404(DeliveryTrip, pk=trip_id)
    ctx = trip_detail_context(trip)
    for trip_order in ctx["trip_orders"]:
        order = trip_order.sales_order
        attach_delivery_order_display(order)
        trip_order.display_address = order.display_address
        trip_order.display_phone = order.display_phone
        trip_order.display_total = order.display_total

    pull_orders = []
    if trip.status in (DeliveryTrip.Status.PREPARING, DeliveryTrip.Status.DEPARTED):
        on_trip = set(trip.trip_orders.values_list("sales_order_id", flat=True))
        for order in pending_delivery_orders():
            if order.delivery_date == trip.trip_date and order.pk not in on_trip:
                attach_delivery_order_display(order)
                pull_orders.append(order)

    return render(
        request,
        "deliveries/trip_detail.html",
        {
            **ctx,
            "pull_orders": pull_orders,
            "grand_total": trip_grand_total(ctx["trip_orders"]),
        },
    )


@require_GET
def pending_delivery_list(request):
    orders = list(pending_delivery_orders())
    rows = []
    for order in orders:
        attach_delivery_order_display(order)
        rows.append(order)
    from django.utils import timezone

    return render(
        request,
        "deliveries/pending_delivery_list.html",
        {
            "orders": rows,
            "pending_count": len(rows),
            "today": timezone.localdate(),
        },
    )


@require_POST
def reschedule_order(request):
    order = get_object_or_404(SalesOrder, pk=request.POST.get("order_id"))
    selected_date = parse_delivery_date(request.POST.get("from_date"))
    try:
        days = int(request.POST.get("days", "0"))
    except ValueError:
        days = 0
    if days not in (1, 2):
        return JsonResponse({"ok": False, "error": "請選擇明天或後天"}, status=400)
    if order.delivery_date != selected_date:
        return JsonResponse({"ok": False, "error": "訂單已不在這天，請重新整理"}, status=400)
    if DeliveryTripOrder.objects.filter(sales_order=order).exists():
        return JsonResponse({"ok": False, "error": "此訂單已排入出車"}, status=400)
    reschedule_sales_order(order, shift_delivery_date(selected_date, days))
    return JsonResponse({"ok": True})


@require_POST
def trip_add_order(request, trip_id):
    trip = get_object_or_404(DeliveryTrip, pk=trip_id)
    try:
        order_id = int(request.POST.get("order_id"))
        sequence = int(request.POST.get("sequence", "9999"))
    except (TypeError, ValueError):
        messages.error(request, "加單資料無效")
        return redirect("deliveries:trip_detail", trip_id=trip.pk)
    try:
        add_order_to_trip(trip, order_id, sequence=sequence)
        messages.success(request, "已拉回今天並加入順序")
    except TripCreationError as exc:
        messages.error(request, str(exc))
    return redirect("deliveries:trip_detail", trip_id=trip.pk)


@require_POST
def trip_reorder(request, trip_id):
    trip = get_object_or_404(DeliveryTrip, pk=trip_id)
    raw = request.POST.getlist("trip_order_ids")
    try:
        ids = [int(x) for x in raw]
    except ValueError:
        messages.error(request, "順序無效")
        return redirect("deliveries:trip_detail", trip_id=trip.pk)
    try:
        reorder_trip_orders(trip, ids)
        messages.success(request, "已更新配送順序")
    except TripCreationError as exc:
        messages.error(request, str(exc))
    return redirect("deliveries:trip_detail", trip_id=trip.pk)
