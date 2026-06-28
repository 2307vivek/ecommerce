from rest_framework import serializers
from apps.catalog.serializers import ProductVariantSerializer
from apps.catalog.models import ProductVariant

class CartItemSerializer(serializers.Serializer):
    variant = ProductVariantSerializer(read_only=True)
    quantity = serializers.IntegerField(read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

class CartResponseSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True, read_only=True)
    grand_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

class CartAddSerializer(serializers.Serializer):
    variant_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=-100, max_value=100) # Negative can decrement
    replace = serializers.BooleanField(default=False)

class CartMergeSerializer(serializers.Serializer):
    guest_cart_id = serializers.UUIDField()
