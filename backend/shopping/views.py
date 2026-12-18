from decimal import Decimal, InvalidOperation
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction, models
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError
from django.utils import timezone

from catalogue.models import Product
from shops.models import CustomerMembership, Shop
from shops.permissions import IsCustomer, IsShopkeeper
from .models import CustomerOrder, ShoppingList, ShoppingListItem, OrderAmendment, OrderEvent, StockReservation, PaymentRecord
from .serializers import (
    CustomerOrderSerializer, PaymentRecordSerializer, ShoppingListCreateSerializer, ShoppingListItemQuantitySerializer,
    ShoppingListItemSerializer, ShoppingListItemWriteSerializer, ShoppingListSerializer,
)
from .services import submit_shopping_list


def customer_membership(user):
    return CustomerMembership.objects.select_related("shop").filter(
        user=user, shop__status=Shop.Status.APPROVED
    ).first()


class ShoppingListListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get(self, request):
        queryset = ShoppingList.objects.filter(customer=request.user).prefetch_related(
            "items__product"
        ).order_by("-updated_at", "-id")
        return Response(ShoppingListSerializer(queryset, many=True).data)

    def post(self, request):
        serializer = ShoppingListCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = customer_membership(request.user)
        if not membership:
            return Response({"code": "ACTIVE_SHOP_MEMBERSHIP_REQUIRED"}, status=403)
        with transaction.atomic():
            # Serialize concurrent list creation for this customer.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            active_count = ShoppingList.objects.filter(
                customer=request.user, status=ShoppingList.Status.ACTIVE
            ).count()
            if active_count >= 2:
                return Response({
                    "code": "ACTIVE_LIST_LIMIT_REACHED",
                    "detail": "A customer can have at most two active shopping lists.",
                }, status=409)
            shopping_list = ShoppingList.objects.create(
                customer=request.user, shop=membership.shop, title=serializer.validated_data["title"]
            )
        return Response(ShoppingListSerializer(shopping_list).data, status=201)


class ShoppingListDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_list(self, request, pk, lock=False):
        queryset = ShoppingList.objects.filter(customer=request.user, pk=pk)
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset)

    def get(self, request, pk):
        shopping_list = self.get_list(request, pk)
        return Response(ShoppingListSerializer(shopping_list).data)

    def patch(self, request, pk):
        shopping_list = self.get_list(request, pk)
        if shopping_list.status != ShoppingList.Status.ACTIVE:
            return Response({"code": "SHOPPING_LIST_NOT_ACTIVE"}, status=409)
        serializer = ShoppingListCreateSerializer(shopping_list, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ShoppingListSerializer(shopping_list).data)

    def delete(self, request, pk):
        shopping_list = self.get_list(request, pk)
        if shopping_list.status != ShoppingList.Status.ACTIVE:
            return Response({"code": "SHOPPING_LIST_NOT_ACTIVE"}, status=409)
        shopping_list.status = ShoppingList.Status.ARCHIVED
        shopping_list.save(update_fields=["status", "updated_at"])
        return Response(status=204)


class ShoppingListItemCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        serializer = ShoppingListItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shopping_list = get_object_or_404(
            ShoppingList, pk=pk, customer=request.user, status=ShoppingList.Status.ACTIVE
        )
        membership = customer_membership(request.user)
        if not membership or membership.shop_id != shopping_list.shop_id:
            return Response({"code": "ACTIVE_SHOP_MEMBERSHIP_REQUIRED"}, status=403)
        product = Product.objects.filter(
            pk=serializer.validated_data["product"], shop=shopping_list.shop, is_active=True
        ).first()
        if not product:
            return Response({"code": "PRODUCT_NOT_AVAILABLE"}, status=404)
        item, created = ShoppingListItem.objects.update_or_create(
            shopping_list=shopping_list,
            product=product,
            defaults={"quantity": serializer.validated_data["quantity"]},
        )
        shopping_list.save(update_fields=["updated_at"])
        return Response(ShoppingListItemSerializer(item).data, status=201 if created else 200)


class ShoppingListItemDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_item(self, request, list_pk, item_pk):
        return get_object_or_404(
            ShoppingListItem.objects.select_related("product", "shopping_list"),
            pk=item_pk, shopping_list_id=list_pk, shopping_list__customer=request.user,
            shopping_list__status=ShoppingList.Status.ACTIVE,
        )

    def patch(self, request, list_pk, item_pk):
        item = self.get_item(request, list_pk, item_pk)
        serializer = ShoppingListItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item.quantity = serializer.validated_data["quantity"]
        item.save(update_fields=["quantity", "updated_at"])
        item.shopping_list.save(update_fields=["updated_at"])
        return Response(ShoppingListItemSerializer(item).data)

    def delete(self, request, list_pk, item_pk):
        item = self.get_item(request, list_pk, item_pk)
        item.delete()
        return Response(status=204)


class SubmitShoppingListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        try:
            order = submit_shopping_list(customer=request.user, shopping_list_id=pk)
        except Exception as exc:
            from rest_framework.exceptions import APIException
            if isinstance(exc, APIException):
                raise
            raise
        return Response(CustomerOrderSerializer(order).data, status=201)


class CustomerOrderListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        return CustomerOrder.objects.filter(customer=self.request.user).select_related(
            "customer", "shop"
        ).prefetch_related("items")


class CustomerOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        return CustomerOrder.objects.filter(customer=self.request.user).select_related(
            "customer", "shop"
        ).prefetch_related("items")


class ShopOrderListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        shop = Shop.objects.filter(owner=self.request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return CustomerOrder.objects.none()
        queryset = CustomerOrder.objects.filter(shop=shop).select_related(
            "customer", "shop"
        ).prefetch_related("items")
        status_filter = self.request.query_params.get("status")
        if status_filter in CustomerOrder.Status.values:
            queryset = queryset.filter(status=status_filter)
        return queryset


class ShopOrderDecisionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        decision = request.data.get("decision")
        if decision not in ("ACCEPT", "REJECT"):
            return Response({"code": "INVALID_DECISION"}, status=400)
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.PENDING:
                return Response({"code": "ORDER_NOT_PENDING", "status": order.status}, status=409)
            previous = order.status
            order.status = CustomerOrder.Status.ACCEPTED if decision == "ACCEPT" else CustomerOrder.Status.REJECTED
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(
                order=order, actor=request.user, event_type=f"SHOP_{decision}",
                from_status=previous, to_status=order.status,
                details={"note": str(request.data.get("note", ""))[:500]},
            )
        return Response(CustomerOrderSerializer(order).data)


class CustomerOrderCancelView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, customer=request.user)
            if order.status != CustomerOrder.Status.PENDING:
                return Response({"code": "CANCELLATION_ONLY_ALLOWED_WHILE_PENDING"}, status=409)
            previous = order.status
            order.status = CustomerOrder.Status.CANCELLED
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="CUSTOMER_CANCELLED",
                                      from_status=previous, to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)


class CustomerOrderAmendmentCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        from .models import OrderAmendment
        changes = request.data.get("items")
        if not isinstance(changes, list) or not changes:
            return Response({"code": "ITEM_CHANGES_REQUIRED"}, status=400)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, customer=request.user)
            if order.status != CustomerOrder.Status.ACCEPTED:
                return Response({"code": "AMENDMENT_ONLY_ALLOWED_AFTER_ACCEPTANCE_BEFORE_PROCESSING"}, status=409)
            if order.amendments.filter(status=OrderAmendment.Status.PENDING).exists():
                return Response({"code": "PENDING_AMENDMENT_EXISTS"}, status=409)
            seen = set()
            normalized = []
            for change in changes:
                if not isinstance(change, dict) or not str(change.get("order_item_id", "")).isdigit():
                    return Response({"code": "INVALID_ITEM_CHANGE"}, status=400)
                item_id = int(change["order_item_id"])
                if item_id in seen:
                    return Response({"code": "DUPLICATE_ORDER_ITEM_CHANGE"}, status=400)
                seen.add(item_id)
                try:
                    quantity = Decimal(str(change["quantity"]))
                except (KeyError, InvalidOperation, TypeError):
                    return Response({"code": "INVALID_QUANTITY", "order_item_id": item_id}, status=400)
                if quantity <= 0 or quantity > Decimal("100000"):
                    return Response({"code": "INVALID_QUANTITY", "order_item_id": item_id}, status=400)
                if not order.items.filter(pk=item_id).exists():
                    return Response({"code": "ORDER_ITEM_NOT_FOUND", "order_item_id": item_id}, status=404)
                normalized.append({"order_item_id": item_id, "quantity": str(quantity)})
            amendment = OrderAmendment.objects.create(order=order, requested_by=request.user, changes={"items": normalized})
            OrderEvent.objects.create(order=order, actor=request.user, event_type="AMENDMENT_REQUESTED",
                                      details={"amendment_id": amendment.id, "items": normalized})
        return Response({"id": amendment.id, "status": amendment.status, "changes": amendment.changes}, status=201)


class ShopOrderAmendmentDecisionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk, amendment_id):
        from django.utils import timezone
        from .models import OrderAmendment
        approve = request.data.get("approve")
        if not isinstance(approve, bool):
            return Response({"code": "APPROVE_BOOLEAN_REQUIRED"}, status=400)
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            amendment = get_object_or_404(OrderAmendment.objects.select_for_update(), pk=amendment_id, order=order)
            if order.status != CustomerOrder.Status.ACCEPTED or amendment.status != OrderAmendment.Status.PENDING:
                return Response({"code": "AMENDMENT_NOT_ACTIONABLE"}, status=409)
            if approve:
                for change in amendment.changes["items"]:
                    item = order.items.select_for_update().get(pk=change["order_item_id"])
                    item.quantity = Decimal(change["quantity"])
                    item.line_total = (item.quantity * item.unit_price).quantize(Decimal("0.01"))
                    item.save(update_fields=["quantity", "line_total"])
                order.subtotal = sum((x.line_total for x in order.items.all()), Decimal("0.00"))
                order.version += 1
                order.save(update_fields=["subtotal", "version", "updated_at"])
            amendment.status = OrderAmendment.Status.APPROVED if approve else OrderAmendment.Status.REJECTED
            amendment.decided_by = request.user
            amendment.decision_note = str(request.data.get("note", ""))[:500]
            amendment.decided_at = timezone.now()
            amendment.save(update_fields=["status", "decided_by", "decision_note", "decided_at"])
            OrderEvent.objects.create(order=order, actor=request.user,
                event_type="AMENDMENT_APPROVED" if approve else "AMENDMENT_REJECTED",
                details={"amendment_id": amendment.id, "note": amendment.decision_note})
        return Response(CustomerOrderSerializer(order).data)


class ShopOrderShortageResolutionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        decisions = request.data.get("decisions")
        if not isinstance(decisions, list) or not decisions:
            raise ValidationError({"code": "BATCH_DECISIONS_REQUIRED"})
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.ACCEPTED:
                return Response({"code": "ORDER_MUST_BE_ACCEPTED"}, status=409)
            ids = [d.get("order_item_id") for d in decisions if isinstance(d, dict)]
            if len(ids) != len(decisions) or len(set(ids)) != len(ids):
                raise ValidationError({"code": "INVALID_BATCH"})
            items = {i.id: i for i in order.items.select_for_update().filter(id__in=ids)}
            if len(items) != len(ids):
                raise ValidationError({"code": "ORDER_ITEM_NOT_FOUND"})
            product_ids = [d.get("substitute_product_id") for d in decisions if d.get("action") == "SUBSTITUTE"]
            substitutes = {p.id: p for p in Product.objects.select_for_update().filter(id__in=product_ids, shop=shop, is_active=True)}
            for decision in decisions:
                item = items[decision["order_item_id"]]
                action = decision.get("action")
                if action == "REMOVE":
                    item.fulfilment_quantity = Decimal("0")
                    item.fulfilment_product = None
                    item.fulfilment_unit_price = None
                elif action == "REDUCE":
                    try:
                        quantity = Decimal(str(decision.get("quantity")))
                    except (InvalidOperation, TypeError):
                        raise ValidationError({"code": "INVALID_QUANTITY", "order_item_id": item.id})
                    if quantity <= 0 or quantity > item.quantity:
                        return Response({"code": "INVALID_QUANTITY", "order_item_id": item.id}, status=400)
                    item.fulfilment_quantity = quantity
                    item.fulfilment_product = None
                    item.fulfilment_unit_price = item.unit_price
                elif action == "SUBSTITUTE":
                    product = substitutes.get(decision.get("substitute_product_id"))
                    if not product:
                        raise ValidationError({"code": "INVALID_SUBSTITUTE_PRODUCT", "order_item_id": item.id})
                    try:
                        quantity = Decimal(str(decision.get("quantity", item.quantity)))
                    except (InvalidOperation, TypeError):
                        return Response({"code": "INVALID_QUANTITY", "order_item_id": item.id}, status=400)
                    if quantity <= 0:
                        return Response({"code": "INVALID_QUANTITY", "order_item_id": item.id}, status=400)
                    item.fulfilment_quantity = quantity
                    item.fulfilment_product = product
                    item.fulfilment_unit_price = product.price
                else:
                    raise ValidationError({"code": "INVALID_SHORTAGE_ACTION", "order_item_id": item.id})
                item.save(update_fields=["fulfilment_quantity", "fulfilment_product", "fulfilment_unit_price"])
            order.subtotal = sum(((i.fulfilment_quantity if i.fulfilment_quantity is not None else i.quantity) *
                                  (i.fulfilment_unit_price if i.fulfilment_unit_price is not None else i.unit_price)
                                  for i in order.items.all()), Decimal("0.00")).quantize(Decimal("0.01"))
            order.version += 1
            order.save(update_fields=["subtotal", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="SHORTAGES_RESOLVED",
                                      details={"decisions": decisions})
        return Response(CustomerOrderSerializer(order).data)


class ShopOrderStartProcessingView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        from catalogue.models import StockAdjustment
        from .models import StockReservation
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.ACCEPTED:
                return Response({"code": "ORDER_MUST_BE_ACCEPTED", "status": order.status}, status=409)
            if order.amendments.filter(status="PENDING").exists():
                return Response({"code": "PENDING_AMENDMENT_MUST_BE_RESOLVED"}, status=409)
            lines = list(order.items.select_related("fulfilment_product", "product").order_by("product_id", "id"))
            requested = {}
            for line in lines:
                qty = line.fulfilment_quantity if line.fulfilment_quantity is not None else line.quantity
                product_id = line.fulfilment_product_id or line.product_id
                if qty > 0:
                    requested[product_id] = requested.get(product_id, Decimal("0")) + qty
            products = {p.id: p for p in Product.objects.select_for_update().filter(
                id__in=requested.keys(), shop=shop).order_by("id")}
            fractional = [{"product_id": product_id, "quantity": str(qty)} for product_id, qty in requested.items() if qty != qty.to_integral_value()]
            if fractional:
                return Response({"code": "FRACTIONAL_STOCK_NOT_SUPPORTED", "items": fractional}, status=400)
            shortages = []
            for product_id, qty in requested.items():
                product = products.get(product_id)
                if not product or product.stock_quantity < qty:
                    shortages.append({"product_id": product_id, "product_name": product.name if product else "",
                                      "required": str(qty), "available": str(product.stock_quantity if product else 0),
                                      "shortage": str(qty - (product.stock_quantity if product else 0))})
            if shortages:
                return Response({"code": "INSUFFICIENT_STOCK", "shortages": shortages}, status=409)
            for product_id, qty in requested.items():
                product = products[product_id]
                product.stock_quantity -= qty
                product.save(update_fields=["stock_quantity", "updated_at"])
                StockAdjustment.objects.create(product=product, delta=-qty, quantity_after=product.stock_quantity,
                    reason=f"Reserved for ShopConnect order {order.id}", adjusted_by=request.user)
            for line in lines:
                qty = line.fulfilment_quantity if line.fulfilment_quantity is not None else line.quantity
                product_id = line.fulfilment_product_id or line.product_id
                if qty > 0:
                    StockReservation.objects.create(order=order, order_item=line, product_id=product_id, quantity=qty)
            previous = order.status
            order.status = CustomerOrder.Status.PROCESSING
            order.processing_started_at = timezone.now()
            order.version += 1
            order.save(update_fields=["status", "processing_started_at", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="PROCESSING_STARTED",
                                      from_status=previous, to_status=order.status,
                                      details={"reserved_products": {str(k): str(v) for k, v in requested.items()}})
        return Response(CustomerOrderSerializer(order).data)


class ShopOrderMarkPackedView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.PROCESSING:
                return Response({"code": "ORDER_MUST_BE_PROCESSING"}, status=409)
            ids = request.data.get("checked_item_ids")
            expected = set(order.items.values_list("id", flat=True))
            if not isinstance(ids, list) or set(ids) != expected or len(ids) != len(expected):
                return Response({"code": "PACKING_CHECKLIST_INCOMPLETE", "required_item_ids": sorted(expected)}, status=400)
            now = timezone.now()
            order.items.update(packed_checked_at=now, packed_checked_by=request.user)
            previous = order.status
            order.status = CustomerOrder.Status.PACKED
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="ORDER_PACKED",
                from_status=previous, to_status=order.status, details={"checked_item_ids": sorted(expected)})
        return Response(CustomerOrderSerializer(order).data)


class CustomerPaymentCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        try:
            amount = Decimal(str(request.data.get("amount")))
        except (InvalidOperation, TypeError):
            return Response({"code": "INVALID_PAYMENT_AMOUNT"}, status=400)
        method = request.data.get("method")
        reference = str(request.data.get("reference", "")).strip()
        key = str(request.data.get("idempotency_key", "")).strip()
        if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")) or method not in PaymentRecord.Method.values or not key or len(key) > 80 or len(reference) > 120:
            return Response({"code": "INVALID_PAYMENT_DETAILS"}, status=400)
        if method == PaymentRecord.Method.UPI and not reference:
            return Response({"code": "UPI_REFERENCE_REQUIRED"}, status=400)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, customer=request.user)
            existing = PaymentRecord.objects.filter(idempotency_key=key).first()
            if existing:
                if existing.order_id != order.id or existing.submitted_by_id != request.user.id:
                    return Response({"code": "IDEMPOTENCY_KEY_CONFLICT"}, status=409)
                return Response(PaymentRecordSerializer(existing).data, status=200)
            if order.status != CustomerOrder.Status.PACKED:
                return Response({"code": "PAYMENT_ONLY_AFTER_PACKED"}, status=409)
            verified = order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            pending = order.payments.filter(status=PaymentRecord.Status.PENDING).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if verified + pending + amount > order.subtotal:
                return Response({"code": "PAYMENT_EXCEEDS_OUTSTANDING", "outstanding_amount": str(max(Decimal("0.00"), order.subtotal-verified-pending))}, status=409)
            payment = PaymentRecord.objects.create(order=order, submitted_by=request.user, amount=amount,
                method=method, reference=reference, idempotency_key=key)
            OrderEvent.objects.create(order=order, actor=request.user, event_type="PAYMENT_SUBMITTED",
                details={"payment_id": payment.id, "amount": str(amount), "method": method})
        return Response(PaymentRecordSerializer(payment).data, status=201)


class ShopPaymentDecisionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk, payment_id):
        decision = request.data.get("decision")
        if decision not in ("VERIFY", "REJECT"):
            return Response({"code": "INVALID_PAYMENT_DECISION"}, status=400)
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            payment = get_object_or_404(PaymentRecord.objects.select_for_update(), pk=payment_id, order=order)
            if order.status != CustomerOrder.Status.PACKED or payment.status != PaymentRecord.Status.PENDING:
                return Response({"code": "PAYMENT_NOT_ACTIONABLE"}, status=409)
            if decision == "VERIFY":
                verified = order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
                if verified + payment.amount > order.subtotal:
                    return Response({"code": "PAYMENT_EXCEEDS_PAYABLE_TOTAL"}, status=409)
                payment.status = PaymentRecord.Status.VERIFIED
                payment.verified_by = request.user
                payment.verified_at = timezone.now()
            else:
                payment.status = PaymentRecord.Status.REJECTED
            payment.verification_note = str(request.data.get("note", ""))[:500]
            payment.save(update_fields=["status", "verified_by", "verified_at", "verification_note"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="PAYMENT_VERIFIED" if decision == "VERIFY" else "PAYMENT_REJECTED",
                details={"payment_id": payment.id, "amount": str(payment.amount), "note": payment.verification_note})
        return Response(PaymentRecordSerializer(payment).data)


class ShopOrderHandoverView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.PACKED:
                return Response({"code": "ORDER_MUST_BE_PACKED"}, status=409)
            paid = order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if paid < order.subtotal:
                return Response({"code": "PAYMENT_NOT_SETTLED", "payable_total": str(order.subtotal),
                    "verified_paid_total": str(paid), "outstanding_amount": str(order.subtotal-paid)}, status=409)
            previous = order.status
            order.status = CustomerOrder.Status.HANDED_OVER
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="ORDER_HANDED_OVER",
                from_status=previous, to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)


class CustomerParcelReceivedView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, customer=request.user)
            if order.status != CustomerOrder.Status.HANDED_OVER:
                return Response({"code": "ORDER_NOT_HANDED_OVER"}, status=409)
            previous = order.status
            order.status = CustomerOrder.Status.PARCEL_RECEIVED
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="PARCEL_RECEIVED",
                from_status=previous, to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)


class ShopOrderCompleteView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        shop = Shop.objects.filter(owner=request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            order = get_object_or_404(CustomerOrder.objects.select_for_update(), pk=pk, shop=shop)
            if order.status != CustomerOrder.Status.PARCEL_RECEIVED:
                return Response({"code": "CUSTOMER_RECEIPT_CONFIRMATION_REQUIRED"}, status=409)
            paid = order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if paid < order.subtotal:
                return Response({"code": "PAYMENT_NOT_SETTLED"}, status=409)
            previous = order.status
            order.status = CustomerOrder.Status.COMPLETED
            order.version += 1
            order.save(update_fields=["status", "version", "updated_at"])
            OrderEvent.objects.create(order=order, actor=request.user, event_type="ORDER_COMPLETED",
                from_status=previous, to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)



class ShopOrderMarkPackedView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsShopkeeper]
    def post(self,request,pk):
        shop=Shop.objects.filter(owner=request.user,status=Shop.Status.APPROVED).first()
        if not shop: return Response({"code":"APPROVED_SHOP_REQUIRED"},status=403)
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,shop=shop)
            if order.status!=CustomerOrder.Status.PROCESSING: return Response({"code":"ORDER_MUST_BE_PROCESSING"},status=409)
            ids=request.data.get("checked_item_ids")
            expected=set(order.items.values_list("id",flat=True))
            if not isinstance(ids,list) or set(ids)!=expected or len(ids)!=len(expected):
                return Response({"code":"PACKING_CHECKLIST_INCOMPLETE","required_item_ids":sorted(expected)},status=400)
            order.items.update(packed_checked_at=timezone.now(),packed_checked_by=request.user)
            previous=order.status; order.status=CustomerOrder.Status.PACKED; order.version+=1
            order.save(update_fields=["status","version","updated_at"])
            OrderEvent.objects.create(order=order,actor=request.user,event_type="ORDER_PACKED",from_status=previous,to_status=order.status,
                details={"checked_item_ids":sorted(expected)})
        return Response(CustomerOrderSerializer(order).data)


class CustomerPaymentCreateView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsCustomer]
    def post(self,request,pk):
        try: amount=Decimal(str(request.data.get("amount")))
        except (InvalidOperation,TypeError): return Response({"code":"INVALID_PAYMENT_AMOUNT"},status=400)
        method=request.data.get("method"); reference=str(request.data.get("reference","")).strip()
        key=str(request.data.get("idempotency_key","")).strip()
        if amount<=0 or amount!=amount.quantize(Decimal("0.01")) or method not in PaymentRecord.Method.values or not key or len(key)>80:
            return Response({"code":"INVALID_PAYMENT_DETAILS"},status=400)
        if method==PaymentRecord.Method.UPI and not reference: return Response({"code":"UPI_REFERENCE_REQUIRED"},status=400)
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,customer=request.user)
            existing=PaymentRecord.objects.filter(idempotency_key=key).first()
            if existing:
                if existing.order_id!=order.id or existing.submitted_by_id!=request.user.id: return Response({"code":"IDEMPOTENCY_KEY_CONFLICT"},status=409)
                return Response(PaymentRecordSerializer(existing).data,status=200)
            if order.status!=CustomerOrder.Status.PACKED: return Response({"code":"PAYMENT_ONLY_AFTER_PACKED"},status=409)
            verified=order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            pending=order.payments.filter(status=PaymentRecord.Status.PENDING).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if verified+pending+amount>order.subtotal:
                return Response({"code":"PAYMENT_EXCEEDS_OUTSTANDING","outstanding_amount":str(max(Decimal("0.00"),order.subtotal-verified-pending))},status=409)
            payment=PaymentRecord.objects.create(order=order,submitted_by=request.user,amount=amount,method=method,reference=reference,idempotency_key=key)
            OrderEvent.objects.create(order=order,actor=request.user,event_type="PAYMENT_SUBMITTED",details={"payment_id":payment.id,"amount":str(amount),"method":method})
        return Response(PaymentRecordSerializer(payment).data,status=201)


class ShopPaymentDecisionView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsShopkeeper]
    def post(self,request,pk,payment_id):
        decision=request.data.get("decision")
        if decision not in ("VERIFY","REJECT"): return Response({"code":"INVALID_PAYMENT_DECISION"},status=400)
        shop=Shop.objects.filter(owner=request.user,status=Shop.Status.APPROVED).first()
        if not shop: return Response({"code":"APPROVED_SHOP_REQUIRED"},status=403)
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,shop=shop)
            payment=get_object_or_404(PaymentRecord.objects.select_for_update(),pk=payment_id,order=order)
            if order.status!=CustomerOrder.Status.PACKED or payment.status!=PaymentRecord.Status.PENDING:
                return Response({"code":"PAYMENT_NOT_ACTIONABLE"},status=409)
            if decision=="VERIFY":
                verified=order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
                if verified+payment.amount>order.subtotal: return Response({"code":"PAYMENT_EXCEEDS_PAYABLE_TOTAL"},status=409)
                payment.status=PaymentRecord.Status.VERIFIED; payment.verified_by=request.user; payment.verified_at=timezone.now()
            else: payment.status=PaymentRecord.Status.REJECTED
            payment.verification_note=str(request.data.get("note",""))[:500]
            payment.save(update_fields=["status","verified_by","verified_at","verification_note"])
            OrderEvent.objects.create(order=order,actor=request.user,event_type="PAYMENT_VERIFIED" if decision=="VERIFY" else "PAYMENT_REJECTED",
                details={"payment_id":payment.id,"amount":str(payment.amount),"note":payment.verification_note})
        return Response(PaymentRecordSerializer(payment).data)


class ShopOrderHandoverView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsShopkeeper]
    def post(self,request,pk):
        shop=Shop.objects.filter(owner=request.user,status=Shop.Status.APPROVED).first()
        if not shop: return Response({"code":"APPROVED_SHOP_REQUIRED"},status=403)
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,shop=shop)
            if order.status!=CustomerOrder.Status.PACKED: return Response({"code":"ORDER_MUST_BE_PACKED"},status=409)
            paid=order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if paid<order.subtotal: return Response({"code":"PAYMENT_NOT_SETTLED","payable_total":str(order.subtotal),"verified_paid_total":str(paid),"outstanding_amount":str(order.subtotal-paid)},status=409)
            previous=order.status; order.status=CustomerOrder.Status.HANDED_OVER; order.version+=1
            order.save(update_fields=["status","version","updated_at"])
            OrderEvent.objects.create(order=order,actor=request.user,event_type="ORDER_HANDED_OVER",from_status=previous,to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)


class CustomerParcelReceivedView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsCustomer]
    def post(self,request,pk):
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,customer=request.user)
            if order.status!=CustomerOrder.Status.HANDED_OVER: return Response({"code":"ORDER_NOT_HANDED_OVER"},status=409)
            previous=order.status; order.status=CustomerOrder.Status.PARCEL_RECEIVED; order.version+=1
            order.save(update_fields=["status","version","updated_at"])
            OrderEvent.objects.create(order=order,actor=request.user,event_type="PARCEL_RECEIVED",from_status=previous,to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)


class ShopOrderCompleteView(APIView):
    permission_classes=[permissions.IsAuthenticated,IsShopkeeper]
    def post(self,request,pk):
        shop=Shop.objects.filter(owner=request.user,status=Shop.Status.APPROVED).first()
        if not shop: return Response({"code":"APPROVED_SHOP_REQUIRED"},status=403)
        with transaction.atomic():
            order=get_object_or_404(CustomerOrder.objects.select_for_update(),pk=pk,shop=shop)
            if order.status!=CustomerOrder.Status.PARCEL_RECEIVED: return Response({"code":"CUSTOMER_RECEIPT_CONFIRMATION_REQUIRED"},status=409)
            paid=order.payments.filter(status=PaymentRecord.Status.VERIFIED).aggregate(total=models.Sum("amount"))["total"] or Decimal("0.00")
            if paid<order.subtotal: return Response({"code":"PAYMENT_NOT_SETTLED"},status=409)
            previous=order.status; order.status=CustomerOrder.Status.COMPLETED; order.version+=1
            order.save(update_fields=["status","version","updated_at"])
            OrderEvent.objects.create(order=order,actor=request.user,event_type="ORDER_COMPLETED",from_status=previous,to_status=order.status)
        return Response(CustomerOrderSerializer(order).data)
