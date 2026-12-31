"""Helpers for delivery list display and trip creation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Prefetch, Q, QuerySet
from django.utils import timezone

from apps.deliveries.models import DeliveryTrip, DeliveryTripOrder
from apps.sales.models import SalesOrder, SalesOrderItem

DELIVERABLE_STATUSES = (
    SalesOrder.Status.CREATED,
    SalesOrder.Status.CONFIRMED,
)

ACTIVE_TRIP_STATUSES = (
    DeliveryTrip.Status.PREPARING,
    DeliveryTrip.Status.DEPARTED,
)


class TripCreationError(Exception):
    """Raised when a delivery trip cannot be created."""


@dataclass
class OrderSummaryLine:
    text: str


def orders_for_delivery_date(delivery_date: date) -> QuerySet[SalesOrder]:
    """Orders due on a date that are not yet assigned to any delivery trip."""
    assigned_ids = DeliveryTripOrder.objects.values_list("sales_order_id", flat=True)

    return (
        SalesOrder.objects.filter(
            status__in=DELIVERABLE_STATUSES,
            delivery_date=delivery_date,
        )
        .exclude(pk__in=assigned_ids)
        .select_related("customer")
        .prefetch_related(
            Prefetch(
                "items",
                queryset=SalesOrderItem.objects.select_related("product").order_by("pk"),
            )
        )
        .order_by("customer__region", "customer__name", "order_no")
    )


def parse_delivery_date(raw: str | None) -> date:
    if not raw:
        return timezone.localdate()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return timezone.localdate()


def shift_delivery_date(current: date, delta_days: int) -> date:
    return current + timedelta(days=delta_days)


def format_quantity(qty: Decimal) -> str:
    normalized = qty.normalize()
    text = format(normalized, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def build_order_summary(order: SalesOrder, max_items: int = 3) -> list[str]:
    items = list(order.items.all())
    lines: list[str] = []
    for item in items[:max_items]:
        name = item.product.name if item.product_id else "商品"
        lines.append(f"{name} × {format_quantity(item.quantity)}")
    extra = len(items) - max_items
    if extra > 0:
        lines.append(f"另有 {extra} 項商品")
    return lines


def total_item_quantity(order: SalesOrder) -> Decimal:
    total = Decimal("0")
    for item in order.items.all():
        total += item.quantity
    return total


def attach_delivery_order_display(order: SalesOrder) -> None:
    """Phone, address, line prices and order total (same rules as sales order list)."""
    from apps.deliveries.print_helpers import (
        order_display_address,
        order_display_phone,
        order_total,
    )

    order.display_phone = order_display_phone(order)
    order.display_address = order_display_address(order)
    order.display_total = order_total(order)


def make_trip_code(trip_date: date, trip_number: int) -> str:
    return f"TRIP-{trip_date.strftime('%Y%m%d')}-{trip_number:02d}"


def next_trip_number(trip_date: date) -> int:
    last = (
        DeliveryTrip.objects.filter(trip_date=trip_date)
        .aggregate(max_num=Max("trip_number"))
        .get("max_num")
    )
    return (last or 0) + 1


@transaction.atomic
def create_delivery_trip(order_ids: list[int], trip_date: date | None = None) -> DeliveryTrip:
    """
    Create a delivery trip with the given orders in list order.
    Rolls back entirely if any order is invalid or already assigned.
    """
    if not order_ids:
        raise TripCreationError("請至少選擇一張訂單")

    trip_date = trip_date or timezone.localdate()

    locked_orders = list(
        SalesOrder.objects.select_for_update()
        .filter(pk__in=order_ids)
        .select_related("customer")
    )

    if len(locked_orders) != len(set(order_ids)):
        raise TripCreationError("部分訂單不存在，請重新整理後再試")

    order_map = {order.pk: order for order in locked_orders}
    ordered_orders = [order_map[pk] for pk in order_ids if pk in order_map]

    assigned = set(
        DeliveryTripOrder.objects.select_for_update()
        .filter(
            sales_order_id__in=order_ids,
            delivery_trip__status__in=ACTIVE_TRIP_STATUSES,
        )
        .values_list("sales_order_id", flat=True)
    )
    if assigned:
        raise TripCreationError("部分訂單已被安排出車，請重新整理後再試")

    for order in ordered_orders:
        if order.status not in DELIVERABLE_STATUSES:
            raise TripCreationError(f"訂單 {order.order_no} 目前無法安排出車")
        if order.status == SalesOrder.Status.CANCELLED:
            raise TripCreationError(f"訂單 {order.order_no} 已作廢")

    trip_number = next_trip_number(trip_date)
    trip = DeliveryTrip.objects.create(
        trip_date=trip_date,
        trip_number=trip_number,
        trip_code=make_trip_code(trip_date, trip_number),
        status=DeliveryTrip.Status.PREPARING,
    )

    for index, order in enumerate(ordered_orders, start=1):
        DeliveryTripOrder.objects.create(
            delivery_trip=trip,
            sales_order=order,
            sequence=index,
            status=DeliveryTripOrder.Status.PENDING,
        )

    return trip


def assigned_sales_order_ids():
    return DeliveryTripOrder.objects.filter(
        delivery_trip__status__in=ACTIVE_TRIP_STATUSES,
    ).values_list("sales_order_id", flat=True)


def pending_delivery_orders():
    return (
        SalesOrder.objects.filter(
            status__in=DELIVERABLE_STATUSES,
            delivery_date__isnull=False,
        )
        .exclude(pk__in=assigned_sales_order_ids())
        .select_related("customer")
        .prefetch_related(
            Prefetch(
                "items",
                queryset=SalesOrderItem.objects.select_related("product").order_by("pk"),
            )
        )
        .order_by("delivery_date", "customer__name", "order_no")
    )


def pending_delivery_count() -> int:
    return pending_delivery_orders().count()


def reschedule_sales_order(order: SalesOrder, new_date: date) -> None:
    order.delivery_date = new_date
    order.save(update_fields=["delivery_date"])


def postpone_sales_orders(order_ids: list[int], *, base_date: date, days: int) -> int:
    target = base_date + timedelta(days=days)
    updated = 0
    for order in SalesOrder.objects.filter(pk__in=order_ids):
        reschedule_sales_order(order, target)
        updated += 1
    return updated


def next_addon_label(trip: DeliveryTrip) -> str:
    count = trip.trip_orders.exclude(addon_label="").count()
    return f"加{count + 1}"


@transaction.atomic
def add_order_to_trip(trip: DeliveryTrip, order_id: int, sequence: int) -> DeliveryTripOrder:
    if trip.status not in ACTIVE_TRIP_STATUSES:
        raise TripCreationError("此趟出車已結束，無法加單")
    order = SalesOrder.objects.select_for_update().filter(pk=order_id).first()
    if order is None:
        raise TripCreationError("找不到訂單")
    if DeliveryTripOrder.objects.filter(sales_order=order).exists():
        raise TripCreationError(f"訂單 {order.order_no} 已在其他出車趟次")
    if order.status not in DELIVERABLE_STATUSES:
        raise TripCreationError(f"訂單 {order.order_no} 目前無法出貨")
    order.delivery_date = trip.trip_date
    order.save(update_fields=["delivery_date"])
    for row in trip.trip_orders.filter(sequence__gte=sequence).select_for_update().order_by("-sequence"):
        row.sequence += 1
        row.save(update_fields=["sequence"])
    return DeliveryTripOrder.objects.create(
        delivery_trip=trip,
        sales_order=order,
        sequence=sequence,
        addon_label=next_addon_label(trip),
        status=DeliveryTripOrder.Status.PENDING,
    )


@transaction.atomic
def reorder_trip_orders(trip: DeliveryTrip, trip_order_ids: list[int]) -> None:
    rows = list(trip.trip_orders.select_for_update().filter(pk__in=trip_order_ids))
    if len(rows) != len(trip_order_ids):
        raise TripCreationError("部分停靠順序已變更，請重新整理")
    row_map = {row.pk: row for row in rows}
    for index, pk in enumerate(trip_order_ids, start=1):
        row = row_map[pk]
        row.sequence = index
        row.save(update_fields=["sequence"])


def trip_detail_context(trip: DeliveryTrip) -> dict:
    trip_orders = (
        trip.trip_orders.select_related("sales_order", "sales_order__customer")
        .prefetch_related(
            Prefetch(
                "sales_order__items",
                queryset=SalesOrderItem.objects.select_related("product").order_by("pk"),
            )
        )
        .order_by("sequence")
    )
    customer_ids = {to.sales_order.customer_id for to in trip_orders}
    return {
        "trip": trip,
        "trip_orders": trip_orders,
        "order_count": trip_orders.count(),
        "customer_count": len(customer_ids),
    }
