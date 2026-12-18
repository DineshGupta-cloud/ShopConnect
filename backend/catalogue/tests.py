from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import AccountProfile
from catalogue.models import Product, StockAdjustment
from shops.models import CustomerMembership, Shop


class CatalogueApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.shopkeeper = User.objects.create_user(
            username="catalogue-owner@example.com",
            email="catalogue-owner@example.com",
            password="unused",
        )
        AccountProfile.objects.create(
            user=self.shopkeeper, role=AccountProfile.Role.SHOPKEEPER
        )
        self.shop = Shop.objects.create(
            owner=self.shopkeeper,
            name="Neighbourhood Mart",
            phone="9876543210",
            address="Market Road",
            pin_code="440001",
            status=Shop.Status.APPROVED,
        )
        self.other_owner = User.objects.create_user(
            username="other-owner@example.com",
            email="other-owner@example.com",
            password="unused",
        )
        AccountProfile.objects.create(
            user=self.other_owner, role=AccountProfile.Role.SHOPKEEPER
        )
        self.other_shop = Shop.objects.create(
            owner=self.other_owner,
            name="Other Mart",
            phone="9876543211",
            address="Other Road",
            pin_code="440002",
            status=Shop.Status.APPROVED,
        )
        self.customer = User.objects.create_user(
            username="customer@example.com",
            email="customer@example.com",
            password="unused",
        )
        AccountProfile.objects.create(
            user=self.customer, role=AccountProfile.Role.CUSTOMER
        )
        CustomerMembership.objects.create(user=self.customer, shop=self.shop)
        self.client = APIClient()

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def create_product(self, **overrides):
        payload = {
            "sku": "RICE-001",
            "name": "Basmati Rice",
            "description": "Premium rice",
            "category": "Grocery",
            "unit": "kg",
            "price": "85.50",
            "is_active": True,
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/shops/me/products/", payload, format="json"
        )

    def test_shopkeeper_can_create_product_and_sku_is_normalized(self):
        self.authenticate(self.shopkeeper)
        response = self.create_product(sku="rice-001")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["sku"], "RICE-001")
        self.assertEqual(response.data["shop"], self.shop.id)
        self.assertEqual(response.data["stock_quantity"], "0.000")

    def test_duplicate_sku_is_rejected_within_same_shop(self):
        self.authenticate(self.shopkeeper)
        self.assertEqual(self.create_product().status_code, 201)
        duplicate = self.create_product(sku="rice-001")
        self.assertEqual(duplicate.status_code, 400)

    def test_same_sku_is_allowed_in_another_shop(self):
        Product.objects.create(
            shop=self.shop,
            sku="COMMON-001",
            name="Salt",
            unit="kg",
            price="20.00",
        )
        Product.objects.create(
            shop=self.other_shop,
            sku="COMMON-001",
            name="Salt",
            unit="kg",
            price="22.00",
        )
        self.assertEqual(Product.objects.filter(sku="COMMON-001").count(), 2)

    def test_shopkeeper_cannot_read_another_shops_product(self):
        product = Product.objects.create(
            shop=self.other_shop,
            sku="OTHER-001",
            name="Oil",
            unit="litre",
            price="150.00",
        )
        self.authenticate(self.shopkeeper)
        response = self.client.get(f"/api/v1/shops/me/products/{product.id}/")
        self.assertEqual(response.status_code, 404)

    def test_customer_sees_only_active_products_from_connected_shop(self):
        active = Product.objects.create(
            shop=self.shop, sku="ACTIVE-001", name="Active item",
            unit="piece", price="10.00", is_active=True,
        )
        Product.objects.create(
            shop=self.shop, sku="INACTIVE-001", name="Inactive item",
            unit="piece", price="12.00", is_active=False,
        )
        Product.objects.create(
            shop=self.other_shop, sku="OTHER-001", name="Other shop item",
            unit="piece", price="15.00", is_active=True,
        )
        self.authenticate(self.customer)
        response = self.client.get("/api/v1/catalogue/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([item["id"] for item in response.data], [active.id])

    def test_customer_cannot_access_shopkeeper_product_management(self):
        self.authenticate(self.customer)
        response = self.client.get("/api/v1/shops/me/products/")
        self.assertEqual(response.status_code, 403)

    def test_stock_adjustment_creates_audit_ledger_entry(self):
        product = Product.objects.create(
            shop=self.shop, sku="STOCK-001", name="Cooking Oil",
            unit="litre", price="140.00", stock_quantity=5,
        )
        self.authenticate(self.shopkeeper)
        response = self.client.post(
            f"/api/v1/shops/me/products/{product.id}/stock-adjustments/",
            {"delta": 7, "reason": "Received supplier delivery"},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        product.refresh_from_db()
        self.assertEqual(product.stock_quantity, 12)
        adjustment = StockAdjustment.objects.get(product=product)
        self.assertEqual(adjustment.delta, 7)
        self.assertEqual(adjustment.quantity_after, 12)
        self.assertEqual(adjustment.adjusted_by, self.shopkeeper)

    def test_stock_adjustment_cannot_make_stock_negative(self):
        product = Product.objects.create(
            shop=self.shop, sku="STOCK-002", name="Wheat Flour",
            unit="kg", price="40.00", stock_quantity=3,
        )
        self.authenticate(self.shopkeeper)
        response = self.client.post(
            f"/api/v1/shops/me/products/{product.id}/stock-adjustments/",
            {"delta": -4, "reason": "Damaged stock removal"},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
        product.refresh_from_db()
        self.assertEqual(product.stock_quantity, 3)
        self.assertEqual(StockAdjustment.objects.filter(product=product).count(), 0)

    def test_unapproved_shopkeeper_cannot_manage_catalogue(self):
        self.shop.status = Shop.Status.PENDING
        self.shop.save(update_fields=["status"])
        self.authenticate(self.shopkeeper)
        response = self.create_product()
        self.assertEqual(response.status_code, 403)
