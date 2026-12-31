"""Print-oriented order line pricing and display helpers (no UI / flow changes)."""

from __future__ import annotations

from decimal import Decimal

from apps.deliveries.services import format_quantity
from apps.sales.models import SalesOrder, SalesOrderItem
from apps.sales.templatetags.sales_order_list_tags import (
    order_display_total,
    order_line_subtotal,
    order_line_unit_price,
)


def order_display_phone(order: SalesOrder) -> str:
    if order.is_walk_in and order.walk_in_phone:
        return order.walk_in_phone
    customer = order.customer
    for number in (customer.phone, customer.phone_2, customer.phone_3):
        if number:
            return number
    return "—"


def order_display_address(order: SalesOrder) -> str:
    return (order.shipping_address or order.customer.address or "").strip() or "—"


def line_pack_count(item: SalesOrderItem) -> str:
    return format_quantity(item.quantity)


def line_unit_price(item: SalesOrderItem, order: SalesOrder) -> Decimal | None:
    return order_line_unit_price(item, order)


def line_subtotal(item: SalesOrderItem, order: SalesOrder) -> Decimal | None:
    return order_line_subtotal(item, order)


def order_total(order: SalesOrder) -> Decimal | None:
    return order_display_total(order)


def trip_grand_total(trip_orders) -> Decimal | None:
    total = Decimal("0")
    for trip_order in trip_orders:
        amount = order_total(trip_order.sales_order)
        if amount is None:
            return None
        total += amount
    return total