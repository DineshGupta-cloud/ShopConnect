from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from rest_framework.exceptions import ValidationError

from catalogue.models import Product
from shops.models import CustomerMembership, Shop
from .models import CustomerOrder, OrderItem, ShoppingList


@transaction.atomic
def submit_shopping_list(*, customer, shopping_list_id):
    membership = CustomerMembership.objects.select_related("shop").filter(
        user=customer, shop__status=Shop.Status.APPROVED
    ).first()
    if not membership:
        raise ValidationError({"code": "ACTIVE_SHOP_MEMBERSHIP_REQUIRED"})

    try:
        shopping_list = ShoppingList.objects.select_for_update().get(
            pk=shopping_list_id, customer=customer, shop=membership.shop,
            status=ShoppingList.Status.ACTIVE,
        )
    except ShoppingList.DoesNotExist:
        raise ValidationError({"code": "SHOPPING_LIST_NOT_FOUND_OR_INACTIVE"})

    items = list(
        shopping_list.items.select_related("product").order_by("product_id")
    )
    if not items:
        raise ValidationError({"code": "EMPTY_SHOPPING_LIST", "detail": "Add at least one item before submitting."})

    # Re-read product rows under locks so prices and active flags are consistent
    # for the order snapshot. Stock is intentionally not reserved at submission.
    product_ids = [item.product_id for item in items]
    products = {
        product.id: product
        for product in Product.objects.select_for_update().filter(
            id__in=product_ids, shop=membership.shop
        ).order_by("id")
    }
    if len(products) != len(product_ids):
        raise ValidationError({"code": "PRODUCT_UNAVAILABLE", "detail": "One or more products no longer belong to this shop."})

    for item in items:
        if not products[item.product_id].is_active:
            raise ValidationError({
                "code": "PRODUCT_INACTIVE",
                "product_id": item.product_id,
                "product_name": products[item.product_id].name,
            })

    order = CustomerOrder.objects.create(
        customer=customer,
        shop=membership.shop,
        source_list=shopping_list,
        status=CustomerOrder.Status.PENDING,
        subtotal=Decimal("0.00"),
    )
    subtotal = Decimal("0.00")
    snapshots = []
    for list_item in items:
        product = products[list_item.product_id]
        line_total = (product.price * list_item.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal += line_total
        snapshots.append(OrderItem(
            order=order,
            product=product,
            product_name=product.name,
            sku=product.sku,
            unit=product.unit,
            quantity=list_item.quantity,
            unit_price=product.price,
            line_total=line_total,
        ))
    OrderItem.objects.bulk_create(snapshots)
    order.subtotal = subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    order.save(update_fields=["subtotal", "updated_at"])
    return order
