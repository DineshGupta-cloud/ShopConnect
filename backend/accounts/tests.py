import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import AccountProfile, OTPChallenge
from shops.models import CustomerInvitation, CustomerMembership, Shop


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
)
class AuthenticationFlowTests(TestCase):
    def setUp(self):
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()
        self.owner = get_user_model().objects.create_user(
            username="owner@example.com", email="owner@example.com", password="unused"
        )
        AccountProfile.objects.create(user=self.owner, role=AccountProfile.Role.SHOPKEEPER)
        self.shop = Shop.objects.create(
            owner=self.owner, name="Local Mart", phone="9876543210",
            address="Main Road", pin_code="440001", status=Shop.Status.APPROVED
        )

    def request_code(self, email, purpose="LOGIN"):
        response = self.client.post("/api/v1/otp/request/", {
            "email": email, "purpose": purpose
        }, format="json")
        self.assertEqual(response.status_code, 202, response.data)
        self.assertTrue(mail.outbox)
        code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        return response.data["challenge_id"], code

    def test_invited_customer_can_verify_otp_and_is_linked_to_one_shop(self):
        email = "customer@example.com"
        CustomerInvitation.objects.create(shop=self.shop, email=email, invited_by=self.owner)
        challenge_id, code = self.request_code(email)
        response = self.client.post("/api/v1/otp/verify/", {
            "challenge_id": challenge_id, "code": code
        }, format="json")

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["user"]["role"], "CUSTOMER")
        customer = get_user_model().objects.get(email=email)
        self.assertEqual(CustomerMembership.objects.get(user=customer).shop, self.shop)
        self.assertEqual(
            CustomerInvitation.objects.get(email=email).status,
            CustomerInvitation.Status.ACCEPTED
        )

    def test_resend_cooldown_returns_same_active_challenge(self):
        email = "customer@example.com"
        CustomerInvitation.objects.create(shop=self.shop, email=email, invited_by=self.owner)
        challenge_id, _ = self.request_code(email)
        repeated = self.client.post("/api/v1/otp/request/", {
            "email": email, "purpose": "LOGIN"
        }, format="json")
        self.assertEqual(repeated.status_code, 202)
        self.assertEqual(repeated.data["challenge_id"], challenge_id)
        self.assertEqual(len(mail.outbox), 1)

    def test_invalid_otp_increments_attempt_count(self):
        email = "customer@example.com"
        CustomerInvitation.objects.create(shop=self.shop, email=email, invited_by=self.owner)
        challenge_id, valid_code = self.request_code(email)
        wrong_code = "000000" if valid_code != "000000" else "000001"
        response = self.client.post("/api/v1/otp/verify/", {
            "challenge_id": challenge_id, "code": wrong_code
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(OTPChallenge.objects.get(id=challenge_id).attempts, 1)

    def test_shopkeeper_signup_creates_pending_shop(self):
        challenge_id, code = self.request_code(
            "newshop@example.com", OTPChallenge.Purpose.SHOPKEEPER_SIGNUP
        )
        verified = self.client.post("/api/v1/otp/verify/", {
            "challenge_id": challenge_id, "code": code
        }, format="json")
        self.assertEqual(verified.status_code, 200, verified.data)

        registered = self.client.post("/api/v1/shops/register/", {
            "signup_token": verified.data["signup_token"],
            "shop_name": "New Shop",
            "owner_name": "Shop Owner",
            "phone": "9876543210",
            "address": "Market Road",
            "pin_code": "440002"
        }, format="json")
        self.assertEqual(registered.status_code, 201, registered.data)
        self.assertEqual(registered.data["status"], Shop.Status.PENDING)
        self.assertEqual(
            AccountProfile.objects.get(user__email="newshop@example.com").role,
            AccountProfile.Role.SHOPKEEPER
        )

    def test_unknown_customer_email_does_not_receive_an_otp(self):
        response = self.client.post("/api/v1/otp/request/", {
            "email": "not-invited@example.com", "purpose": "LOGIN"
        }, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.data["challenge_id"])
        self.assertEqual(OTPChallenge.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)


class ShopApprovalAndPermissionsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = get_user_model().objects.create_superuser(
            username="admin@example.com", email="admin@example.com", password="StrongPass123!"
        )
        self.owner = get_user_model().objects.create_user(
            username="pending@example.com", email="pending@example.com"
        )
        AccountProfile.objects.create(user=self.owner, role=AccountProfile.Role.SHOPKEEPER)
        self.shop = Shop.objects.create(
            owner=self.owner, name="Pending Store", phone="9876543210",
            address="Station Road", pin_code="440003"
        )

    def test_platform_admin_can_approve_pending_shop(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/v1/admin/shops/{self.shop.id}/review/",
            {"action": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.status, Shop.Status.APPROVED)
        self.assertEqual(self.shop.reviewed_by, self.admin)

    def test_shopkeeper_cannot_access_admin_review_queue(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get("/api/v1/admin/shops/pending/")
        self.assertEqual(response.status_code, 403)

    def test_rejection_requires_a_reason(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/v1/admin/shops/{self.shop.id}/review/",
            {"action": "reject"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.shop.refresh_from_db()
        self.assertEqual(self.shop.status, Shop.Status.PENDING)


class PasswordAuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="password-shop@example.com",
            email="password-shop@example.com",
            password="InitialPass123!",
        )
        AccountProfile.objects.create(user=self.user, role=AccountProfile.Role.SHOPKEEPER)

    def test_user_can_sign_in_with_email_and_password(self):
        response = self.client.post("/api/v1/auth/password/login/", {
            "email": "PASSWORD-SHOP@example.com",
            "password": "InitialPass123!",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["user"]["role"], "SHOPKEEPER")
        self.assertIn("access", response.data)

    def test_authenticated_user_can_set_password_after_otp_login(self):
        user_without_password = get_user_model().objects.create_user(
            username="new-shop@example.com", email="new-shop@example.com"
        )
        AccountProfile.objects.create(user=user_without_password, role=AccountProfile.Role.SHOPKEEPER)
        self.client.force_authenticate(user_without_password)
        response = self.client.post("/api/v1/auth/password/set/", {
            "current_password": "",
            "new_password": "NewStrongPass123!",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        user_without_password.refresh_from_db()
        self.assertTrue(user_without_password.check_password("NewStrongPass123!"))

    def test_password_change_requires_current_password(self):
        self.client.force_authenticate(self.user)
        response = self.client.post("/api/v1/auth/password/set/", {
            "current_password": "wrong-password",
            "new_password": "NewStrongPass123!",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["code"], "CURRENT_PASSWORD_INVALID")
