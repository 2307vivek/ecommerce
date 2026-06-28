from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from .models import Category, Brand, Product, ProductVariant

User = get_user_model()

class CatalogTests(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Electronics", slug="electronics")
        self.brand = Brand.objects.create(name="SuperBrand", slug="superbrand")
        
        self.product = Product.objects.create(
            name="Laptop 15",
            slug="laptop-15",
            description="A great laptop",
            price=999.99,
            category=self.category,
            brand=self.brand
        )
        
        self.variant = ProductVariant.objects.create(
            product=self.product,
            name="8GB RAM / 256GB SSD",
            sku="LAP15-8-256",
            price=999.99
        )
        
        # Setup stock
        self.inventory = self.variant.inventory
        self.inventory.stock_quantity = 50
        self.inventory.save()

        # Users
        self.admin_user = User.objects.create_superuser('admin@example.com', 'password123')
        self.customer = User.objects.create_user('customer@example.com', 'password123')

        self.product_list_url = reverse('product-list')
        self.product_detail_url = reverse('product-detail', kwargs={'pk': self.product.id})

    def test_product_list_and_details_public(self):
        response = self.client.get(self.product_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Laptop 15")

        response = self.client.get(self.product_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['variants']), 1)
        self.assertEqual(response.data['variants'][0]['sku'], "LAP15-8-256")
        self.assertEqual(response.data['variants'][0]['available_stock'], 50)

    def test_product_filtering(self):
        # Create another product with different brand
        another_brand = Brand.objects.create(name="OtherBrand", slug="otherbrand")
        Product.objects.create(
            name="Phone 5",
            slug="phone-5",
            description="Compact phone",
            price=499.99,
            category=self.category,
            brand=another_brand
        )
        
        response = self.client.get(f"{self.product_list_url}?brand_slug=superbrand")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Laptop 15")

        response = self.client.get(f"{self.product_list_url}?min_price=600.00")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['name'], "Laptop 15")

    def test_product_search(self):
        response = self.client.get(f"{self.product_list_url}?search=laptop")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)

        response = self.client.get(f"{self.product_list_url}?search=nonexistent")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 0)

    def test_admin_update_stock_success(self):
        self.client.force_authenticate(user=self.admin_user)
        update_url = reverse('product-update-stock', kwargs={'pk': self.product.id})
        
        payload = {
            'variant_id': str(self.variant.id),
            'quantity': 120
        }
        response = self.client.post(update_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['available_stock'], 120)

    def test_customer_update_stock_forbidden(self):
        self.client.force_authenticate(user=self.customer)
        update_url = reverse('product-update-stock', kwargs={'pk': self.product.id})
        
        payload = {
            'variant_id': str(self.variant.id),
            'quantity': 120
        }
        response = self.client.post(update_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_soft_delete_product(self):
        self.client.force_authenticate(user=self.admin_user)
        
        # Verify it is initially active & exists
        self.assertTrue(Product.objects.filter(id=self.product.id).exists())

        # Perform delete (should soft delete)
        response = self.client.delete(self.product_detail_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        # Check: standard manager excludes soft-deleted items
        self.assertFalse(Product.objects.filter(id=self.product.id).exists())
        
        # Check: all_objects manager includes soft-deleted items
        product_deleted = Product.all_objects.get(id=self.product.id)
        self.assertTrue(product_deleted.is_deleted)
        
        # Check: restore functionality
        product_deleted.restore()
        self.assertTrue(Product.objects.filter(id=self.product.id).exists())
