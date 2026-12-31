from decimal import Decimal

from django import template

register = template.Library()


def _positive_decimal(value) -> Decimal | None:
    if value is None:
        return None
    try:
        amount = Decimal(value)
    except (TypeError, ValueError):
        return None
    if amount <= 0:
        return None
    return amount


def _stored_line_unit_price(item) -> Decimal | None:
    for candidate in (
        item.unit_price,
        getattr(item, "sale_price_snapshot", None),
        getattr(item, "original_unit_price", None),
    ):
        amount = _positive_decimal(candidate)
        if amount is not None:
            return amount
    return None


def resolve_order_list_line_unit_price(item, order) -> Decimal | None:
    """Same sources as touch order save: line snapshot, then customer / standard price."""
    stored = _stored_line_unit_price(item)
    if stored is not None:
        return stored

    from apps.sales.services.customer_product_price import resolve_sale_price_detail

    product = getattr(item, "product", None)
    if product is None:
        return None
    customer = order.customer
    price, _source, _version = resolve_sale_price_detail(
        product,
        customer,
        as_of=order.order_date,
    )
    return _positive_decimal(price)


def _line_subtotal(item, order) -> Decimal | None:
    unit = resolve_order_list_line_unit_price(item, order)
    if unit is None:
        return None
    return Decimal(item.quantity) * unit


@register.filter
def order_line_unit_price(item, order):
    return resolve_order_list_line_unit_price(item, order)


@register.filter
def order_line_subtotal(item, order):
    return _line_subtotal(item, order)


@register.filter
def order_display_total(order):
    total = Decimal("0")
    has_item = False
    for item in order.items.all():
        has_item = True
        sub = _line_subtotal(item, order)
        if sub is None:
            return None
        total += sub
    if not has_item:
        return None
    return total