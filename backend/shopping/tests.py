from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import AccountProfile
from catalogue.models import Product
from shops.models import CustomerMembership, Shop
from shopping.models import CustomerOrder, OrderItem, ShoppingList


class ShoppingListAndOrderApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.shopkeeper = User.objects.create_user(
            username="shop-owner@example.com", email="shop-owner@example.com", password="unused"
        )
        AccountProfile.objects.create(user=self.shopkeeper, role=AccountProfile.Role.SHOPKEEPER)
        self.shop = Shop.objects.create(
            owner=self.shopkeeper, name="Local Store", phone="9876543210",
            address="Main Road", pin_code="440001", status=Shop.Status.APPROVED,
        )
        self.customer = User.objects.create_user(
            username="buyer@example.com", email="buyer@example.com", password="unused"
        )
        AccountProfile.objects.create(user=self.customer, role=AccountProfile.Role.CUSTOMER)
        CustomerMembership.objects.create(user=self.customer, shop=self.shop)
        self.other_customer = User.objects.create_user(
            username="other-buyer@example.com", email="other-buyer@example.com", password="unused"
        )
        AccountProfile.objects.create(user=self.other_customer, role=AccountProfile.Role.CUSTOMER)
        self.client = APIClient()
        self.client.force_authenticate(user=self.customer)
        self.rice = Product.objects.create(
            shop=self.shop, sku="RICE-001", name="Basmati Rice", unit="kg",
            price="85.50", stock_quantity=20,
        )
        self.oil = Product.objects.create(
            shop=self.shop, sku="OIL-001", name="Cooking Oil", unit="litre",
            price="140.00", stock_quantity=10,
        )

    def create_list(self, title="Weekly groceries"):
        return self.client.post("/api/v1/shopping-lists/", {"title": title}, format="json")

    def test_customer_can_create_and_list_shopping_lists(self):
        response = self.create_list()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["shop"], self.shop.id)
        self.assertEqual(response.data["status"], ShoppingList.Status.ACTIVE)
        self.assertEqual(len(self.client.get("/api/v1/shopping-lists/").data), 1)

    def test_customer_cannot_create_more_than_two_active_lists(self):
        self.assertEqual(self.create_list("List one").status_code, 201)
        self.assertEqual(self.create_list("List two").status_code, 201)
        response = self.create_list("List three")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["code"], "ACTIVE_LIST_LIMIT_REACHED")

    def test_archiving_a_list_frees_an_active_slot(self):
        first = self.create_list("List one").data["id"]
        self.assertEqual(self.create_list("List two").status_code, 201)
        self.assertEqual(self.client.delete(f"/api/v1/shopping-lists/{first}/").status_code, 204)
        self.assertEqual(self.create_list("List three").status_code, 201)

    def test_customer_can_add_update_and_remove_list_items(self):
        list_id = self.create_list().data["id"]
        added = self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.rice.id, "quantity": "2.500"}, format="json",
        )
        self.assertEqual(added.status_code, 201, added.data)
        self.assertEqual(added.data["current_unit_price"], "85.50")
        item_id = added.data["id"]
        updated = self.client.patch(
            f"/api/v1/shopping-lists/{list_id}/items/{item_id}/",
            {"quantity": "3.000"}, format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["quantity"], "3.000")
        self.assertEqual(
            self.client.delete(f"/api/v1/shopping-lists/{list_id}/items/{item_id}/").status_code, 204
        )

    def test_adding_same_product_updates_quantity_instead_of_duplicate(self):
        list_id = self.create_list().data["id"]
        url = f"/api/v1/shopping-lists/{list_id}/items/"
        first = self.client.post(url, {"product": self.rice.id, "quantity": "1"}, format="json")
        second = self.client.post(url, {"product": self.rice.id, "quantity": "4"}, format="json")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(ShoppingList.objects.get(pk=list_id).items.count(), 1)
        self.assertEqual(second.data["quantity"], "4.000")

    def test_customer_cannot_add_product_from_another_shop_or_inactive_product(self):
        list_id = self.create_list().data["id"]
        other_product = Product.objects.create(
            shop=Shop.objects.create(
                owner=self._new_shopkeeper(), name="Other Shop", phone="9876543211",
                address="Other Road", pin_code="440002", status=Shop.Status.APPROVED,
            ),
            sku="OTHER-1", name="Other product", unit="piece", price="5.00",
        )
        response = self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": other_product.id, "quantity": "1"}, format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.rice.is_active = False
        self.rice.save(update_fields=["is_active"])
        response = self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.rice.id, "quantity": "1"}, format="json",
        )
        self.assertEqual(response.status_code, 404)

    def _new_shopkeeper(self):
        User = get_user_model()
        user = User.objects.create_user(username="other-shop@example.com", email="other-shop@example.com", password="unused")
        AccountProfile.objects.create(user=user, role=AccountProfile.Role.SHOPKEEPER)
        return user

    def test_submission_creates_pending_order_with_immutable_price_snapshot(self):
        list_id = self.create_list().data["id"]
        self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.rice.id, "quantity": "2"}, format="json",
        )
        self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.oil.id, "quantity": "1"}, format="json",
        )
        response = self.client.post(f"/api/v1/shopping-lists/{list_id}/submit/", {}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        order = CustomerOrder.objects.get(pk=response.data["id"])
        self.assertEqual(order.status, CustomerOrder.Status.PENDING)
        self.assertEqual(order.subtotal, Decimal("311.00"))
        self.assertEqual(order.items.count(), 2)
        rice_snapshot = order.items.get(product=self.rice)
        self.rice.price = Decimal("99.00")
        self.rice.name = "Updated rice name"
        self.rice.save(update_fields=["price", "name"])
        rice_snapshot.refresh_from_db()
        self.assertEqual(rice_snapshot.product_name, "Basmati Rice")
        self.assertEqual(rice_snapshot.unit_price, Decimal("85.50"))
        self.assertEqual(rice_snapshot.line_total, Decimal("171.00"))

    def test_submission_does_not_reserve_or_decrement_stock(self):
        list_id = self.create_list().data["id"]
        self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.rice.id, "quantity": "2"}, format="json",
        )
        response = self.client.post(f"/api/v1/shopping-lists/{list_id}/submit/", {}, format="json")
        self.assertEqual(response.status_code, 201)
        self.rice.refresh_from_db()
        self.assertEqual(self.rice.stock_quantity, 20)

    def test_empty_list_cannot_be_submitted(self):
        list_id = self.create_list().data["id"]
        response = self.client.post(f"/api/v1/shopping-lists/{list_id}/submit/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "EMPTY_SHOPPING_LIST")

    def test_submitted_order_is_visible_to_its_customer_and_shopkeeper_only(self):
        list_id = self.create_list().data["id"]
        self.client.post(
            f"/api/v1/shopping-lists/{list_id}/items/",
            {"product": self.rice.id, "quantity": "1"}, format="json",
        )
        created = self.client.post(f"/api/v1/shopping-lists/{list_id}/submit/", {}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/orders/").data[0]["id"], created.data["id"])
        self.client.force_authenticate(user=self.other_customer)
        self.assertEqual(self.client.get(f"/api/v1/orders/{created.data['id']}/").status_code, 404)
        self.client.force_authenticate(user=self.shopkeeper)
        shop_orders = self.client.get("/api/v1/shops/me/orders/")
        self.assertEqual(shop_orders.status_code, 200)
        self.assertEqual(shop_orders.data[0]["id"], created.data["id"])
