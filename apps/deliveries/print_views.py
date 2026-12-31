"""Standalone print pages for delivery trips (no admin chrome)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from django.shortcuts import get_object_or_404, render

from apps.deliveries.models import DeliveryTrip
from apps.deliveries.print_helpers import (
    line_pack_count,
    line_subtotal,
    line_unit_price,
    order_display_address,
    order_display_phone,
    order_total,
)
from apps.deliveries.services import trip_detail_context
from apps.sales.models import SalesOrder


@dataclass
class _LineRow:
    product_name: str
    pack_count: str
    unit_price: Decimal
    subtotal: Decimal


def _lines_for_order(order: SalesOrder) -> list[_LineRow]:
    rows: list[_LineRow] = []
    for item in order.items.all():
        unit = line_unit_price(item, order)
        sub = line_subtotal(item, order)
        if unit is None or sub is None:
            continue
        name = item.product.name if item.product_id else "商品"
        rows.append(
            _LineRow(
                product_name=name,
                pack_count=line_pack_count(item),
                unit_price=unit,
                subtotal=sub,
            )
        )
    return rows


def _route_stop_context(trip_order) -> dict | None:
    order = trip_order.sales_order
    total = order_total(order)
    if total is None:
        total = Decimal("0")
    line_rows = _lines_for_order(order)
    simple_lines = [{"product_name": r.product_name, "pack_count": r.pack_count} for r in line_rows]
    return {
        "sequence": trip_order.sequence,
        "customer_name": order.customer.name,
        "phone": order_display_phone(order),
        "address": order_display_address(order),
        "lines": simple_lines,
        "stop_total": total,
    }


def build_route_sheet_context(trip: DeliveryTrip) -> dict:
    ctx = trip_detail_context(trip)
    stops: list[dict] = []
    grand = Decimal("0")
    for trip_order in ctx["trip_orders"]:
        stop = _route_stop_context(trip_order)
        if stop:
            stops.append(stop)
            grand += stop["stop_total"]
    return {"trip": trip, "stops": stops, "grand_total": grand}


def build_receipts_context(trip: DeliveryTrip) -> dict:
    ctx = trip_detail_context(trip)
    receipts: list[dict] = []
    for trip_order in ctx["trip_orders"]:
        order = trip_order.sales_order
        total = order_total(order)
        if total is None:
            continue
        line_rows = _lines_for_order(order)
        if not line_rows:
            continue
        receipts.append(
            {
                "date": trip.trip_date,
                "customer_name": order.customer.name,
                "phone": order_display_phone(order),
                "address": order_display_address(order),
                "lines": line_rows,
                "total": total,
            }
        )
    return {"trip": trip, "receipts": receipts}


def _autoprint(request) -> bool:
    return request.GET.get("print", "").strip() == "1"


def trip_print_route_sheet(request, trip_id: int):
    trip = get_object_or_404(DeliveryTrip, pk=trip_id)
    return render(
        request,
        "deliveries/print_route_sheet.html",
        {
            **build_route_sheet_context(trip),
            "autoprint": _autoprint(request),
        },
    )


def trip_print_customer_receipts(request, trip_id: int):
    trip = get_object_or_404(DeliveryTrip, pk=trip_id)
    return render(
        request,
        "deliveries/print_customer_receipts.html",
        {
            **build_receipts_context(trip),
            "autoprint": _autoprint(request),
        },
    )