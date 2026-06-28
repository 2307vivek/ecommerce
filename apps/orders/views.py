from decimal import Decimal
from django.db import transaction
from rest_framework import viewsets, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import action
from django.utils import timezone
from .models import Order, OrderItem
from .serializers import OrderCheckoutSerializer, OrderDetailSerializer
from apps.cart.cart_store import CartStore
from apps.coupons.models import Coupon
from apps.inventory.models import Inventory

class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = OrderDetailSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_staff or user.role == 'admin':
            return Order.objects.all().prefetch_related('items__variant', 'user', 'coupon')
        return Order.objects.filter(user=user).prefetch_related('items__variant', 'user', 'coupon')

    def create(self, request, *args, **kwargs):
        """Checkout endpoint"""
        serializer = OrderCheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        shipping_address = serializer.validated_data['shipping_address']
        coupon_code = serializer.validated_data.get('coupon_code')
        
        user_cart_id = str(request.user.id)
        cart_items = CartStore.get_cart_items(user_cart_id)
        
        if not cart_items:
            return Response({"error": "Shopping cart is empty"}, status=status.HTTP_400_BAD_REQUEST)
            
        subtotal = sum(item['total_price'] for item in cart_items)
        discount_amount = Decimal('0.00')
        coupon = None
        
        if coupon_code:
            try:
                coupon = Coupon.objects.get(code__iexact=coupon_code)
                if coupon.is_valid and subtotal >= coupon.min_order_value:
                    discount_amount = coupon.calculate_discount(subtotal)
                else:
                    return Response({"error": "Invalid or expired coupon"}, status=status.HTTP_400_BAD_REQUEST)
            except Coupon.DoesNotExist:
                return Response({"error": "Coupon not found"}, status=status.HTTP_404_NOT_FOUND)
                
        total_amount = subtotal - discount_amount

        # Atomic transaction for stock checking & reservation
        try:
            with transaction.atomic():
                # 1. Lock inventory records
                variant_ids = [item['variant'].id for item in cart_items]
                inventories = {
                    inv.variant_id: inv 
                    for inv in Inventory.objects.select_for_update().filter(variant_id__in=variant_ids)
                }
                
                order_items_to_create = []
                
                # 2. Check and deduct stock
                for item in cart_items:
                    var = item['variant']
                    qty = item['quantity']
                    
                    inv = inventories.get(var.id)
                    if not inv or inv.available_quantity < qty:
                        raise ValueError(f"Product variant {var} is out of stock or insufficient quantity.")
                        
                    # Deduct stock
                    inv.stock_quantity -= qty
                    inv.save()
                    
                    order_items_to_create.append((var, qty, var.final_price))
                
                # 3. Increment coupon usage if set
                if coupon:
                    coupon.times_used += 1
                    coupon.save()

                # 4. Create Order
                order = Order.objects.create(
                    user=request.user,
                    shipping_address=shipping_address,
                    coupon=coupon,
                    subtotal=subtotal,
                    discount_amount=discount_amount,
                    total_amount=total_amount,
                    status='pending',
                    payment_status='pending'
                )
                
                # 5. Create OrderItems
                for var, qty, price in order_items_to_create:
                    OrderItem.objects.create(
                        order=order,
                        variant=var,
                        quantity=qty,
                        price=price
                    )
                
                # 6. Clear shopping cart
                CartStore.clear(user_cart_id)

                # Trigger notifications or low stock checks (can be run via Celery)
                # We will import low stock checks here to run eagerly/asynchronously
                from apps.notifications.tasks import check_low_stock_alerts
                transaction.on_commit(lambda: check_low_stock_alerts.delay(variant_ids))
                
                # Send Order Confirmation Notification
                from apps.notifications.tasks import send_order_email
                transaction.on_commit(lambda: send_order_email.delay(str(order.id), 'order_placed'))

                return Response(OrderDetailSerializer(order).data, status=status.HTTP_201_CREATED)

        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": "An error occurred during checkout. Please try again."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel order and restore stock"""
        order = self.get_object()
        
        if order.status in ['shipped', 'cancelled']:
            return Response(
                {"error": f"Cannot cancel an order that is already {order.status}."},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        with transaction.atomic():
            order.status = 'cancelled'
            order.save()
            
            # Restore stock
            for item in order.items.all():
                try:
                    inv = Inventory.objects.select_for_update().get(variant=item.variant)
                    inv.stock_quantity += item.quantity
                    inv.save()
                except Inventory.DoesNotExist:
                    continue
                    
            if order.coupon:
                order.coupon.times_used = max(0, order.coupon.times_used - 1)
                order.coupon.save()

        # Send Cancellation Email
        from apps.notifications.tasks import send_order_email
        send_order_email.delay(str(order.id), 'order_cancelled')
        
        return Response(OrderDetailSerializer(order).data)
