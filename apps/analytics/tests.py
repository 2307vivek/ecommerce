from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from apps.catalog.models import Category, Brand, Product, ProductVariant
from apps.orders.models import Order, OrderItem

User = get_user_model()

class AnalyticsTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user('customer@example.com', 'password123')
        self.trending_url = reverse('analytics_trending')
        
        category = Category.objects.create(name="Electronics", slug="electronics")
        brand = Brand.objects.create(name="SuperBrand", slug="superbrand")
        
        # Product 1
        self.product1 = Product.objects.create(
            name="Laptop A", slug="laptop-a", description="A", price=100.00, category=category, brand=brand
        )
        self.variant1 = ProductVariant.objects.create(product=self.product1, name="8GB", sku="LAP-A")
        self.variant1.inventory.stock_quantity = 10
        self.variant1.inventory.save()
        
        # Product 2
        self.product2 = Product.objects.create(
            name="Laptop B", slug="laptop-b", description="B", price=200.00, category=category, brand=brand
        )
        self.variant2 = ProductVariant.objects.create(product=self.product2, name="16GB", sku="LAP-B")
        self.variant2.inventory.stock_quantity = 10
        self.variant2.inventory.save()

    def test_trending_products_fallback(self):
        # Without any paid orders, returns products sorted by created_at (recently added)
        response = self.client.get(self.trending_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)
        # Should be sorted recently created first (Laptop B created after A)
        self.assertEqual(response.data[0]['name'], "Laptop B")

    def test_trending_products_ranking(self):
        # Create a paid order purchasing Laptop A (3 units)
        order = Order.objects.create(
            user=self.customer, shipping_address="Addr", subtotal=300.00, discount_amount=0.00, total_amount=300.00,
            status='paid', payment_status='completed'
        )
        OrderItem.objects.create(order=order, variant=self.variant1, quantity=3, price=100.00)
        
        # Create a paid order purchasing Laptop B (1 unit)
        order2 = Order.objects.create(
            user=self.customer, shipping_address="Addr", subtotal=200.00, discount_amount=0.00, total_amount=200.00,
            status='paid', payment_status='completed'
        )
        OrderItem.objects.create(order=order2, variant=self.variant2, quantity=1, price=200.00)
        
        # Run trending endpoint: Laptop A sold 3 units, Laptop B sold 1 unit.
        # Laptop A should be first because sales count is higher!
        response = self.client.get(self.trending_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]['name'], "Laptop A")
        self.assertEqual(response.data[1]['name'], "Laptop B")
