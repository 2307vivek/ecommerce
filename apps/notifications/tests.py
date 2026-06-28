from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth import get_user_model
from apps.orders.models import Order
from apps.coupons.models import Coupon
from apps.catalog.models import Category, Brand, Product, ProductVariant
from apps.notifications.models import Notification
from apps.inventory.models import Inventory
from .tasks import (
    send_order_email,
    generate_invoice_pdf,
    check_low_stock_alerts,
    expire_coupons,
    generate_daily_sales_report
)

User = get_user_model()

class NotificationTaskTests(TestCase):
    def setUp(self):
        self.customer = User.objects.create_user('customer@example.com', 'password123')
        
        # Catalog setup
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
        self.inventory = self.variant.inventory
        
        # Order setup
        self.order = Order.objects.create(
            user=self.customer,
            shipping_address="Test address",
            subtotal=1000.00,
            discount_amount=0.00,
            total_amount=1000.00,
            status='pending',
            payment_status='pending'
        )

    def test_send_order_email_task(self):
        # Trigger task directly (ran eagerly in testing)
        send_order_email(str(self.order.id), 'order_placed')
        
        # Verify notification created
        notifications = Notification.objects.filter(user=self.customer, notification_type='email_order_placed')
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.first().recipient, 'customer@example.com')
        self.assertIn('pending payment', notifications.first().body)

    def test_generate_invoice_pdf_task(self):
        generate_invoice_pdf(str(self.order.id))
        
        # Verify notification created
        notifications = Notification.objects.filter(user=self.customer, notification_type='invoice_generation')
        self.assertEqual(notifications.count(), 1)
        self.assertIn('INVOICE', notifications.first().body)

    def test_check_low_stock_alerts_task(self):
        # 1. Set stock below threshold (threshold is 10, let's set to 5)
        self.inventory.stock_quantity = 5
        self.inventory.low_stock_threshold = 10
        self.inventory.save()
        
        # Run task
        alerts = check_low_stock_alerts([self.variant.id])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0], str(self.variant.id))
        
        # Verify alert notification is logged
        notifications = Notification.objects.filter(notification_type='low_stock_alert')
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.first().recipient, 'admin@ecommerce.com')
        self.assertIn('LAP15-8', notifications.first().body)

    def test_expire_coupons_task(self):
        # Create an expired coupon that is active
        coupon = Coupon.objects.create(
            code="EXPIRED_10",
            discount_type="percentage",
            discount_value=10.00,
            active=True,
            expiry_date=timezone.now() - timedelta(days=2)
        )
        
        # Run task
        count = expire_coupons()
        self.assertEqual(count, 1)
        
        # Verify coupon is deactivated
        coupon.refresh_from_db()
        self.assertFalse(coupon.active)

    def test_generate_daily_sales_report_task(self):
        # Mark order paid to generate revenue
        self.order.payment_status = 'completed'
        self.order.status = 'paid'
        self.order.save()
        
        # Run daily sales report task
        report = generate_daily_sales_report()
        self.assertEqual(report['total_orders'], 1)
        self.assertEqual(report['paid_orders'], 1)
        self.assertEqual(report['revenue'], 1000.00)
        
        # Verify report notification is created
        notifications = Notification.objects.filter(notification_type='daily_sales_report')
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.first().recipient, 'management@ecommerce.com')
