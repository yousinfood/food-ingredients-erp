from decimal import Decimal

from django.test import TestCase

from apps.inventory.models import Product
from apps.inventory.services.product_import import ProductImportReport, execute_import, run_sync_from_rows


class ProductImportStandardPriceTests(TestCase):
    def _base_product(self, **kwargs):
        defaults = dict(
            product_kind=Product.ProductKind.FINISHED,
            unit=Product.Unit.PACK,
            is_active=True,
            is_for_sale=True,
            is_sellable=True,
        )
        defaults.update(kwargs)
        return defaults

    def test_sync_from_sheet_售價_column(self):
        rows = [
            [
                "產品編號",
                "產品名稱",
                "規格",
                "單位",
                "是否販售",
                "可做原料",
                "啟用",
                "備註",
                "成本",
                "售價",
            ],
            ["FG-SHEET", "Sheet 價格品", "", "包", "✓", "✗", "✓", "", "", "123.45"],
        ]
        run_sync_from_rows(rows)
        self.assertEqual(Product.objects.get(sku="FG-SHEET").standard_price, Decimal("123.45"))

    def test_standard_price_from_成本_when_售價_empty(self):
        rows = [
            [
                "產品編號",
                "產品名稱",
                "規格",
                "單位",
                "是否販售",
                "可做原料",
                "啟用",
                "備註",
                "成本",
                "售價",
            ],
            ["FG0021", "活力Q6", "", "包", "✓", "✗", "✓", "", "380", ""],
        ]
        run_sync_from_rows(rows)
        product = Product.objects.get(sku="FG0021")
        self.assertEqual(product.unit_cost, Decimal("380"))
        self.assertEqual(product.standard_price, Decimal("380"))

    def test_fallback_when_售價_empty(self):
        rows = [
            ["產品編號", "產品名稱", "單位", "是否販售", "可做原料", "啟用", "售價"],
            ["FG0001", "有信1號", "包", "✓", "✗", "✓", ""],
        ]
        run_sync_from_rows(rows)
        self.assertEqual(Product.objects.get(sku="FG0001").standard_price, Decimal("850"))

    def test_preserves_standard_price_when_no_sheet_or_fallback(self):
        Product.objects.create(
            sku="FG0047",
            name="忠／小粗粒粉",
            category="有信品牌粉",
            standard_price=Decimal("100"),
            **self._base_product(),
        )
        rows = [
            ["產品編號", "產品名稱", "產品分類", "單位", "是否販售", "可做原料", "啟用"],
            ["FG0047", "忠／小粗粒粉", "天然澱粉", "包", "✓", "✗", "✓"],
        ]
        run_sync_from_rows(rows)
        self.assertEqual(Product.objects.get(sku="FG0047").standard_price, Decimal("100"))

    def test_sheet_售價_overrides_existing(self):
        Product.objects.create(
            sku="FG-OLD",
            name="舊價",
            standard_price=Decimal("50"),
            **self._base_product(),
        )
        report = ProductImportReport()
        report._parsed_rows = [
            {
                "row_number": 2,
                "sku": "FG-OLD",
                "name": "舊價",
                "category": "",
                "brand": "",
                "series": "",
                "spec": "",
                "unit_label": "包",
                "is_for_sale": True,
                "is_sellable": True,
                "can_be_raw_material": False,
                "is_active": True,
                "notes": "",
                "unit_cost": None,
                "standard_price": Decimal("99"),
                "product_kind": Product.ProductKind.FINISHED,
                "packaging": {"sales_unit": Product.SalesUnit.PACK},
            }
        ]
        execute_import(report)
        self.assertEqual(Product.objects.get(sku="FG-OLD").standard_price, Decimal("99"))