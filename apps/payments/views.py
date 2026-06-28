import uuid
from django.db import transaction
from rest_framework import views, permissions, status
from rest_framework.response import Response
from apps.orders.models import Order
from .models import Transaction
from .serializers import PaymentSubmitSerializer, WebhookPaymentSerializer, TransactionSerializer
from apps.notifications.tasks import send_order_email, generate_invoice_pdf

class PaymentSubmitView(views.APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id, user=request.user)
        except Order.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

        if order.payment_status == 'completed':
            return Response({"error": "Order is already paid"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = PaymentSubmitSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        card_number = serializer.validated_data['card_number']
        
        # Generate transaction
        tx_id = f"tx_{uuid.uuid4().hex[:16]}"
        
        # Mock payment gateway logic:
        # If card number ends with 0000, we mock a failure.
        is_success = not card_number.endswith('0000')

        with transaction.atomic():
            tx = Transaction.objects.create(
                order=order,
                amount=order.total_amount,
                provider='MockGateway',
                transaction_id=tx_id,
                status='completed' if is_success else 'failed',
                error_message=None if is_success else "Mock payment failed: Insufficient funds"
            )

            if is_success:
                order.payment_status = 'completed'
                order.status = 'paid'
                order.save()
                
                # Trigger Invoice PDF Generation Celery Task
                generate_invoice_pdf.delay(str(order.id))
                
                # Send Order Paid Email Notification
                send_order_email.delay(str(order.id), 'order_paid')
            else:
                order.payment_status = 'failed'
                order.save()

        return Response({
            "message": "Payment processed" if is_success else "Payment failed",
            "transaction": TransactionSerializer(tx).data
        }, status=status.HTTP_200_OK if is_success else status.HTTP_400_BAD_REQUEST)

class WebhookPaymentView(views.APIView):
    permission_classes = (permissions.AllowAny,)  # In production, secure with secret tokens or IP restrictions

    def post(self, request):
        serializer = WebhookPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tx_id = serializer.validated_data['transaction_id']
        status_val = serializer.validated_data['status']
        err_msg = serializer.validated_data.get('error_message')

        try:
            tx = Transaction.objects.get(transaction_id=tx_id)
        except Transaction.DoesNotExist:
            return Response({"error": "Transaction not found"}, status=status.HTTP_404_NOT_FOUND)

        with transaction.atomic():
            tx.status = status_val
            tx.error_message = err_msg
            tx.save()

            order = tx.order
            if status_val == 'completed':
                order.payment_status = 'completed'
                order.status = 'paid'
                order.save()
                generate_invoice_pdf.delay(str(order.id))
                send_order_email.delay(str(order.id), 'order_paid')
            elif status_val == 'failed':
                order.payment_status = 'failed'
                order.save()

        return Response({"message": "Webhook processed successfully"})

class RefundView(views.APIView):
    permission_classes = (permissions.IsAdminUser,)

    def post(self, request, order_id):
        try:
            order = Order.objects.get(id=order_id)
        except Order.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)

        if order.payment_status != 'completed':
            return Response({"error": "Only completed payments can be refunded"}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # Create refund transaction
            refund_tx_id = f"ref_{uuid.uuid4().hex[:16]}"
            Transaction.objects.create(
                order=order,
                amount=order.total_amount,
                provider='MockGateway',
                transaction_id=refund_tx_id,
                status='refunded'
            )

            order.payment_status = 'refunded'
            order.status = 'cancelled'
            order.save()

            # Restore Stock
            from apps.inventory.models import Inventory
            for item in order.items.all():
                try:
                    inv = Inventory.objects.select_for_update().get(variant=item.variant)
                    inv.stock_quantity += item.quantity
                    inv.save()
                except Inventory.DoesNotExist:
                    continue

        send_order_email.delay(str(order.id), 'order_refunded')
        return Response({"message": "Order refunded successfully", "order_status": order.status, "payment_status": order.payment_status})
