from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from .models import Coupon

User = get_user_model()

class CouponTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user('customer@example.com', 'password123')
        self.apply_url = reverse('coupon_apply')
        
        # Valid coupon
        self.valid_coupon = Coupon.objects.create(
            code="SAVE10",
            discount_type="percentage",
            discount_value=10.00,
            min_order_value=100.00,
            active=True,
            expiry_date=timezone.now() + timedelta(days=5),
            usage_limit=5
        )
        
        # Expired coupon
        self.expired_coupon = Coupon.objects.create(
            code="EXPIRED",
            discount_type="flat",
            discount_value=20.00,
            min_order_value=50.00,
            active=True,
            expiry_date=timezone.now() - timedelta(days=1),
            usage_limit=5
        )

    def test_coupon_application_success(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'code': 'SAVE10',
            'order_amount': 200.00
        }
        response = self.client.post(self.apply_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(float(response.data['discount']), 20.00)
        self.assertEqual(float(response.data['new_total']), 180.00)

    def test_coupon_application_min_order_value_not_met(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'code': 'SAVE10',
            'order_amount': 50.00
        }
        response = self.client.post(self.apply_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_coupon_application_expired(self):
        self.client.force_authenticate(user=self.customer)
        payload = {
            'code': 'EXPIRED',
            'order_amount': 100.00
        }
        response = self.client.post(self.apply_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
        
    def test_coupon_limit_reached(self):
        self.client.force_authenticate(user=self.customer)
        
        # Mark usage limit reached
        self.valid_coupon.times_used = 5
        self.valid_coupon.save()
        
        payload = {
            'code': 'SAVE10',
            'order_amount': 200.00
        }
        response = self.client.post(self.apply_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
