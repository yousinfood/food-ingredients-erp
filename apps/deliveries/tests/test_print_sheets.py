from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.deliveries.services import create_delivery_trip
from apps.inventory.models import Product
from apps.sales.models import Customer, SalesOrder, SalesOrderItem

PROOF_DIR = Path(__file__).resolve().parents[3] / "agent-tools"


class DeliveryPrintSheetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="print-user", password="test-pass-123")
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        self.customer_mingbai = Customer.objects.create(
            code="CUS-S019",
            name="一中街紅豆餅",
            phone="2640436",
            address="台南市金華路二段289巷38號",
        )
        self.customer_huo = Customer.objects.create(
            code="CUS-E003",
            name="勝利早點",
            phone="2386043",
            address="台南市勝利路119號",
        )
        self.product_mingbai = Product.objects.create(
            sku="FG0013",
            name="明白1",
            standard_price=Decimal("450"),
            is_sellable=True,
            is_for_sale=True,
        )
        self.product_huo = Product.objects.create(
            sku="FG0021",
            name="活力Q6",
            standard_price=Decimal("380"),
            is_sellable=True,
            is_for_sale=True,
        )
        self.order_mingbai = SalesOrder.objects.create(
            order_no="SO-20260725-003",
            customer=self.customer_mingbai,
            status=SalesOrder.Status.CREATED,
            order_date=self.today,
            delivery_date=self.today,
            shipping_address=self.customer_mingbai.address,
        )
        SalesOrderItem.objects.create(
            sales_order=self.order_mingbai,
            product=self.product_mingbai,
            quantity=Decimal("6"),
            unit_price=Decimal("0"),
            sale_price_snapshot=Decimal("0"),
        )
        self.order_huo = SalesOrder.objects.create(
            order_no="SO-20260731-001",
            customer=self.customer_huo,
            status=SalesOrder.Status.CREATED,
            order_date=self.today,
            delivery_date=self.today,
            shipping_address=self.customer_huo.address,
        )
        SalesOrderItem.objects.create(
            sales_order=self.order_huo,
            product=self.product_huo,
            quantity=Decimal("10"),
            unit_price=Decimal("0"),
            sale_price_snapshot=Decimal("0"),
        )
        self.trip = create_delivery_trip(
            [self.order_huo.pk, self.order_mingbai.pk],
            trip_date=self.today,
        )

    def test_route_sheet_uses_trip_sequence_and_totals(self):
        url = reverse("deliveries:trip_print_route", args=[self.trip.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertNotIn("儀表板", html)
        self.assertNotIn("base.html", html)
        self.assertIn("第 1 站", html)
        self.assertIn("第 2 站", html)
        self.assertIn("勝利早點", html)
        self.assertIn("一中街紅豆餅", html)
        self.assertIn("活力Q6", html)
        self.assertIn("明白1", html)
        self.assertIn("$3800.00", html)
        self.assertIn("$2700.00", html)
        self.assertIn("$6500.00", html)
        self.assertLess(html.index("第 1 站"), html.index("第 2 站"))
        self.assertLess(html.index("勝利早點"), html.index("一中街紅豆餅"))

    def test_customer_receipt_shows_prices(self):
        url = reverse("deliveries:trip_print_receipts", args=[self.trip.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("有信粉行", html)
        self.assertIn("簽名", html)
        self.assertIn("收現", html)
        self.assertIn("$450.00", html)
        self.assertIn("$2700.00", html)
        self.assertIn("$380.00", html)
        self.assertIn("$3800.00", html)

    def test_save_print_proof_html_for_real_orders(self):
        PROOF_DIR.mkdir(parents=True, exist_ok=True)
        route = self.client.get(reverse("deliveries:trip_print_route", args=[self.trip.pk]))
        receipts = self.client.get(reverse("deliveries:trip_print_receipts", args=[self.trip.pk]))
        (PROOF_DIR / "print_route_sheet_proof.html").write_text(
            route.content.decode(),
            encoding="utf-8",
        )
        (PROOF_DIR / "print_customer_receipt_proof.html").write_text(
            receipts.content.decode(),
            encoding="utf-8",
        )
        self.assertIn("明白1", route.content.decode())
        self.assertIn("活力Q6", receipts.content.decode())