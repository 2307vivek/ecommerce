from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from apps.catalog.models import Category, Brand, Product, ProductVariant
from apps.cart.cart_store import CartStore
from apps.coupons.models import Coupon
from .models import Order

User = get_user_model()

class OrderTests(APITestCase):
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
            name="8GB RAM / 256GB SSD",
            sku="LAP15-8-256",
            price=1000.00
        )
        
        self.variant.inventory.stock_quantity = 5
        self.variant.inventory.save()

        self.customer = User.objects.create_user('customer@example.com', 'password123')
        self.checkout_url = reverse('order-list')

        # Coupon
        self.coupon = Coupon.objects.create(
            code="SAVE10",
            discount_type="flat",
            discount_value=100.00,
            min_order_value=500.00,
            active=True,
            expiry_date=timezone.now() + timedelta(days=5)
        )

    def test_checkout_success(self):
        self.client.force_authenticate(user=self.customer)
        
        # Add item to user cart
        CartStore.add_to_cart(str(self.customer.id), self.variant.id, 2)

        payload = {
            'shipping_address': '123 E-Commerce St, Tech City',
            'coupon_code': 'SAVE10'
        }
        
        response = self.client.post(self.checkout_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(float(response.data['subtotal']), 2000.00)
        self.assertEqual(float(response.data['discount_amount']), 100.00)
        self.assertEqual(float(response.data['total_amount']), 1900.00)
        self.assertEqual(response.data['status'], 'pending')
        
        # Verify cart cleared
        self.assertEqual(len(CartStore.get_cart_items(str(self.customer.id))), 0)
        
        # Verify stock decremented (5 -> 3)
        self.variant.inventory.refresh_from_db()
        self.assertEqual(self.variant.inventory.stock_quantity, 3)

    def test_checkout_insufficient_stock(self):
        self.client.force_authenticate(user=self.customer)
        
        # Add item to user cart (exceeding stock)
        CartStore.add_to_cart(str(self.customer.id), self.variant.id, 2)
        
        # Directly decrement stock to 1 in DB
        self.variant.inventory.stock_quantity = 1
        self.variant.inventory.save()

        payload = {
            'shipping_address': '123 E-Commerce St, Tech City'
        }
        
        # Checkout should fail because stock is only 1 but cart quantity is 2
        response = self.client.post(self.checkout_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_cancel_order_restores_stock(self):
        self.client.force_authenticate(user=self.customer)
        
        # Place order
        CartStore.add_to_cart(str(self.customer.id), self.variant.id, 2)
        payload = {'shipping_address': '123 E-Commerce St'}
        response = self.client.post(self.checkout_url, payload, format='json')
        order_id = response.data['id']
        
        # Verify stock decremented (5 -> 3)
        self.variant.inventory.refresh_from_db()
        self.assertEqual(self.variant.inventory.stock_quantity, 3)
        
        # Cancel order
        cancel_url = reverse('order-cancel', kwargs={'pk': order_id})
        cancel_response = self.client.post(cancel_url)
        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_response.data['status'], 'cancelled')
        
        # Verify stock restored (3 -> 5)
        self.variant.inventory.refresh_from_db()
        self.assertEqual(self.variant.inventory.stock_quantity, 5)
