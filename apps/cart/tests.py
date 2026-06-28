from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from apps.catalog.models import Category, Brand, Product, ProductVariant
from .cart_store import CartStore

User = get_user_model()

class CartTests(APITestCase):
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
        
        self.cart_url = reverse('cart_detail')
        self.cart_items_url = reverse('cart_items')
        self.cart_merge_url = reverse('cart_merge')

    def test_guest_cart_flow(self):
        # 1. Retrieve cart (creates guest cart ID if none provided)
        response = self.client.get(self.cart_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('cart_id', response.data)
        guest_cart_id = response.data['cart_id']
        self.assertEqual(len(response.data['items']), 0)

        # 2. Add item to guest cart
        self.client.credentials(HTTP_X_GUEST_CART_ID=guest_cart_id)
        payload = {
            'variant_id': str(self.variant.id),
            'quantity': 2
        }
        response = self.client.post(self.cart_items_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['items']), 1)
        self.assertEqual(response.data['items'][0]['quantity'], 2)
        self.assertEqual(float(response.data['grand_total']), 2000.00)

    def test_cart_stock_validation(self):
        response = self.client.get(self.cart_url)
        guest_cart_id = response.data['cart_id']
        
        self.client.credentials(HTTP_X_GUEST_CART_ID=guest_cart_id)
        
        # Try to add more than stock (stock is 5)
        payload = {
            'variant_id': str(self.variant.id),
            'quantity': 10
        }
        response = self.client.post(self.cart_items_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_user_cart_flow(self):
        self.client.force_authenticate(user=self.customer)
        
        # Add item
        payload = {
            'variant_id': str(self.variant.id),
            'quantity': 1
        }
        response = self.client.post(self.cart_items_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['cart_id'], str(self.customer.id))
        self.assertEqual(len(response.data['items']), 1)

    def test_cart_merging_on_login(self):
        # 1. Setup guest cart with items
        guest_cart_id = "550e8400-e29b-41d4-a716-446655440000"
        CartStore.add_to_cart(guest_cart_id, self.variant.id, 2)
        
        # 2. Authenticate user
        self.client.force_authenticate(user=self.customer)
        
        # 3. Call merge endpoint
        payload = {
            'guest_cart_id': guest_cart_id
        }
        response = self.client.post(self.cart_merge_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['cart_id'], str(self.customer.id))
        self.assertEqual(len(response.data['items']), 1)
        self.assertEqual(response.data['items'][0]['quantity'], 2)
        
        # 4. Verify guest cart is cleared
        self.assertEqual(len(CartStore.get_cart_items(guest_cart_id)), 0)
