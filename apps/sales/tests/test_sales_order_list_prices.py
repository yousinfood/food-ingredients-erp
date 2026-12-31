from decimal import Decimal
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.inventory.models import Product
from apps.sales.models import Customer, CustomerProductPrice, SalesOrder, SalesOrderItem
from apps.sales.templatetags.sales_order_list_tags import (
    order_display_total,
    order_line_subtotal,
    order_line_unit_price,
    resolve_order_list_line_unit_price,
)


class SalesOrderListPriceDisplayTests(SimpleTestCase):
    def test_unit_price_prefers_positive_line_unit_price(self):
        item = Mock()
        order = Mock()
        item.unit_price = Decimal("12.50")
        item.sale_price_snapshot = Decimal("99")
        item.product = Mock(standard_price=Decimal("88"))
        item.quantity = Decimal("2")
        self.assertEqual(resolve_order_list_line_unit_price(item, order), Decimal("12.50"))
        self.assertEqual(order_line_subtotal(item, order), Decimal("25.00"))

    def test_zero_line_unit_price_falls_back_to_customer_price(self):
        item = Mock()
        order = Mock()
        order.customer = Mock()
        order.order_date = timezone.localdate()
        item.unit_price = Decimal("0")
        item.sale_price_snapshot = Decimal("0")
        item.original_unit_price = Decimal("0")
        item.quantity = Decimal("2")
        item.product = Mock()
        with patch(
            "apps.sales.services.customer_product_price.resolve_sale_price_detail",
            return_value=(Decimal("580"), "customer", 1),
        ):
            self.assertEqual(resolve_order_list_line_unit_price(item, order), Decimal("580"))
            self.assertEqual(order_line_subtotal(item, order), Decimal("1160"))

    def test_total_matches_sum_of_line_subtotals(self):
        order = Mock()
        a = Mock()
        a.unit_price = Decimal("10")
        a.sale_price_snapshot = None
        a.original_unit_price = None
        a.product = Mock()
        a.quantity = Decimal("3")
        b = Mock()
        b.unit_price = Decimal("2.5")
        b.sale_price_snapshot = None
        b.original_unit_price = None
        b.product = Mock()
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
            unit_price=Decimal("0"),
            sale_price_snapshot=Decimal("0"),
            original_unit_price=Decimal("0"),
        )

    def test_sales_order_list_resolves_standard_price_when_line_is_zero(self):
        response = self.client.get(reverse("sales:sales_order_list"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("$999.00", html)
        self.assertIn("$2497.50", html)


class SalesOrderListRealDbFallbackTests(TestCase):
    """Customer price used when line unit_price was stored as 0 at order time."""

    def setUp(self):
        self.client = Client()
        user = get_user_model().objects.create_user(username="list-price-cpp", password="test")
        self.client.force_login(user)
        today = timezone.localdate()
        self.customer = Customer.objects.create(code="WIN01", name="勝利早點", phone="2386043")
        self.product = Product.objects.create(
            sku="FG0021",
            name="活力Q6",
            is_active=True,
            is_for_sale=True,
            product_kind=Product.ProductKind.FINISHED,
        )
        CustomerProductPrice.objects.create(
            customer=self.customer,
            product=self.product,
            price=Decimal("120"),
            effective_from=today,
            is_active=True,
        )
        self.order = SalesOrder.objects.create(
            order_no="SO-20260731-001",
            customer=self.customer,
            status=SalesOrder.Status.CREATED,
            order_date=today,
            delivery_date=today,
        )
        SalesOrderItem.objects.create(
            sales_order=self.order,
            product=self.product,
            quantity=Decimal("10"),
            unit_price=Decimal("0"),
            sale_price_snapshot=Decimal("0"),
            original_unit_price=Decimal("0"),
        )

    def test_list_shows_customer_price_for_legacy_zero_lines(self):
        response = self.client.get(reverse("sales:sales_order_list"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("SO-20260731-001", html)
        self.assertIn("$120.00", html)
        self.assertIn("$1200.00", html)