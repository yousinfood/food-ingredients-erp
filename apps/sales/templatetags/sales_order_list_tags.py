from decimal import Decimal

from django import template

register = template.Library()


def _resolve_unit_price(item) -> Decimal | None:
    if item.unit_price is not None:
        return Decimal(item.unit_price)
    snapshot = getattr(item, "sale_price_snapshot", None)
    if snapshot is not None:
        return Decimal(snapshot)
    product = getattr(item, "product", None)
    if product is not None and product.standard_price is not None:
        return Decimal(product.standard_price)
    return None


def _line_subtotal(item) -> Decimal | None:
    unit = _resolve_unit_price(item)
    if unit is None:
        return None
    return Decimal(item.quantity) * unit


@register.filter
def order_line_unit_price(item):
    return _resolve_unit_price(item)


@register.filter
def order_line_subtotal(item):
    return _line_subtotal(item)


@register.filter
def order_display_total(order):
    total = Decimal("0")
    has_item = False
    for item in order.items.all():
        has_item = True
        sub = _line_subtotal(item)
        if sub is None:
            return None
        total += sub
    if not has_item:
        return None
    return total