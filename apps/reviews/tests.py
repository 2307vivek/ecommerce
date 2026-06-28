from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from apps.catalog.models import Category, Brand, Product
from .models import Review

User = get_user_model()

class ReviewTests(APITestCase):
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

        self.customer1 = User.objects.create_user('cust1@example.com', 'password123')
        self.customer2 = User.objects.create_user('cust2@example.com', 'password123')
        
        self.review_list_url = reverse('review-list')

    def test_create_review_authenticated(self):
        self.client.force_authenticate(user=self.customer1)
        payload = {
            'product': str(self.product.id),
            'rating': 5,
            'comment': 'Awesome laptop, highly recommended!'
        }
        response = self.client.post(self.review_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['rating'], 5)
        self.assertEqual(response.data['user']['email'], 'cust1@example.com')

    def test_create_review_unauthenticated_fails(self):
        payload = {
            'product': str(self.product.id),
            'rating': 5,
            'comment': 'Awesome!'
        }
        response = self.client.post(self.review_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_duplicate_review_fails(self):
        self.client.force_authenticate(user=self.customer1)
        
        # Write first review
        payload = {
            'product': str(self.product.id),
            'rating': 5,
            'comment': 'First review'
        }
        response = self.client.post(self.review_list_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Attempt second review on same product
        payload['comment'] = 'Second review'
        response = self.client.post(self.review_list_url, payload, format='json')
        # DRF/Django raises IntegrityError or ValidationError depending on unique constraints
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_reviews_public(self):
        # Create a review directly
        Review.objects.create(
            product=self.product,
            user=self.customer1,
            rating=4,
            comment="Good product"
        )
        
        # Anyone can view reviews
        response = self.client.get(f"{self.review_list_url}?product={self.product.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['results']), 1)
        self.assertEqual(response.data['results'][0]['rating'], 4)
