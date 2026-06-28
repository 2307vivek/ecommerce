from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from apps.catalog.models import Category, Brand, Product, ProductVariant
from apps.orders.models import Order, OrderItem
from .models import Transaction

User = get_user_model()

class PaymentTests(APITestCase):
    def setUp(self):
        category = Category.objects.create(name="Electronics", slug="electronics")
        brand = Brand.objects.create(name="SuperBrand", slug="superbrand")
        
        self.product = Product.objects.create(
            name="Laptop 15",
            slug="laptop-15",
            description="A great laptop",
            price=1000.00,
            category=category,
            brand=brand
        )
        
        self.variant = ProductVariant.objects.create(
            product=self.product,
            name="8GB RAM",
            sku="LAP15-8",
            price=1000.00
        )
        self.variant.inventory.stock_quantity = 5
        self.variant.inventory.save()

        self.customer = User.objects.create_user('customer@example.com', 'password123')
        self.admin = User.objects.create_superuser('admin@example.com', 'password123')

        # Create a pending order
        self.order = Order.objects.create(
            user=self.customer,
            shipping_address="Test address",
            subtotal=1000.00,
            discount_amount=0.00,
            total_amount=1000.00,
            status='pending',
            payment_status='pending'
        )
        OrderItem.objects.create(
            order=self.order,
            variant=self.variant,
            quantity=1,
            price=1000.00
        )

        self.pay_url = reverse('payment_submit', kwargs={'order_id': self.order.id})
        self.webhook_url = reverse('payment_webhook')
        self.refund_url = reverse('payment_refund', kwargs={'order_id': self.order.id})

    def test_payment_submit_success(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'card_number': '1111222233334444',
            'expiry': '12/28',
            'cvv': '123'
        }
        response = self.client.post(self.pay_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], "Payment processed")
        
        # Verify transaction and order status
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, 'completed')
        self.assertEqual(self.order.status, 'paid')
        
        tx = Transaction.objects.get(order=self.order)
        self.assertEqual(tx.status, 'completed')

    def test_payment_submit_failure(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'card_number': '1111222233330000',  # Ends in 0000 = failure
            'expiry': '12/28',
            'cvv': '123'
        }
        response = self.client.post(self.pay_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, 'failed')
        
        tx = Transaction.objects.get(order=self.order)
        self.assertEqual(tx.status, 'failed')

    def test_webhook_processing(self):
        # Create a transaction
        tx = Transaction.objects.create(
            order=self.order,
            amount=1000.00,
            provider='MockGateway',
            transaction_id='tx_test_123',
            status='pending'
        )

        payload = {
            'transaction_id': 'tx_test_123',
            'status': 'completed'
        }
        response = self.client.post(self.webhook_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        tx.refresh_from_db()
        self.assertEqual(tx.status, 'completed')
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, 'completed')
        self.assertEqual(self.order.status, 'paid')

    def test_admin_refund_restores_stock(self):
        # Mark order as completed payment
        self.order.payment_status = 'completed'
        self.order.status = 'paid'
        self.order.save()
        
        # Set stock level
        self.variant.inventory.stock_quantity = 2
        self.variant.inventory.save()

        # Try to refund as customer (should fail)
        self.client.force_authenticate(user=self.customer)
        response = self.client.post(self.refund_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        # Refund as admin (should succeed)
        self.client.force_authenticate(user=self.admin)
        response = self.client.post(self.refund_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify status updates
        self.order.refresh_from_db()
        self.assertEqual(self.order.payment_status, 'refunded')
        self.assertEqual(self.order.status, 'cancelled')
        
        # Verify stock restored (2 + 1 order item qty = 3)
        self.variant.inventory.refresh_from_db()
        self.assertEqual(self.variant.inventory.stock_quantity, 3)
