from rest_framework import serializers
from .models import Order, OrderItem
from apps.catalog.serializers import ProductVariantSerializer
from apps.accounts.serializers import UserSerializer
from apps.coupons.serializers import CouponSerializer

class OrderItemSerializer(serializers.ModelSerializer):
    variant = ProductVariantSerializer(read_only=True)
    total_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ('id', 'variant', 'quantity', 'price', 'total_price')

class OrderDetailSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    coupon = CouponSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ('id', 'user', 'status', 'payment_status', 'coupon', 'shipping_address', 'subtotal', 'discount_amount', 'total_amount', 'items', 'created_at')

class OrderCheckoutSerializer(serializers.Serializer):
    shipping_address = serializers.CharField(required=True)
    coupon_code = serializers.CharField(required=False, allow_blank=True, allow_null=True)
