from decimal import Decimal
from unittest.mock import Mock

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.inventory.models import Product
from apps.sales.models import Customer, SalesOrder, SalesOrderItem
from apps.sales.templatetags.sales_order_list_tags import (
    order_display_total,
    order_line_subtotal,
    order_line_unit_price,
)


class SalesOrderListPriceDisplayTests(SimpleTestCase):
    def test_unit_price_prefers_line_unit_price(self):
        item = Mock()
        item.unit_price = Decimal("12.50")
        item.sale_price_snapshot = Decimal("99")
        item.product = Mock(standard_price=Decimal("88"))
        item.quantity = Decimal("2")
        self.assertEqual(order_line_unit_price(item), Decimal("12.50"))
        self.assertEqual(order_line_subtotal(item), Decimal("25.00"))

    def test_total_matches_sum_of_line_subtotals(self):
        order = Mock()
        a = Mock()
        a.unit_price = Decimal("10")
        a.sale_price_snapshot = None
        a.product = Mock(standard_price=None)
        a.quantity = Decimal("3")
        b = Mock()
        b.unit_price = Decimal("2.5")
        b.sale_price_snapshot = None
        b.product = Mock(standard_price=None)
        b.quantity = Decimal("4")
        order.items.all.return_value = [a, b]
        self.assertEqual(order_display_total(order), Decimal("40.00"))


class SalesOrderListPricePageTests(TestCase):
    def setUp(self):
        self.client = Client()
        user = get_user_model().objects.create_user(username="list-price-proof", password="test")
        self.client.force_login(user)
        self.customer = Customer.objects.create(
            code="PRICE01",
            name="示範麵包店",
            phone="0912345678",
            address="台中市西區示范路 1 号",
        )
        self.product = Product.objects.create(
            sku="FG-PRICE",
            name="高筋麵粉",
            is_active=True,
            is_for_sale=True,
            product_kind=Product.ProductKind.FINISHED,
            standard_price=Decimal("999"),
        )
        today = timezone.localdate()
        self.order = SalesOrder.objects.create(
            order_no="SO-PRICE-PROOF",
            customer=self.customer,
            status=SalesOrder.Status.CONFIRMED,
            order_date=today,
            delivery_date=today,
        )
        SalesOrderItem.objects.create(
            sales_order=self.order,
            product=self.product,
            quantity=Decimal("2.5"),
            unit_price=Decimal("12.50"),
            sale_price_snapshot=Decimal("12.50"),
            original_unit_price=Decimal("12.50"),
        )

    def test_sales_order_list_renders_unit_subtotal_and_total(self):
        response = self.client.get(reverse("sales:sales_order_list"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("$12.50", html)
        self.assertIn("$31.25", html)
        self.assertIn("0912345678", html)