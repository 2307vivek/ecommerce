import logging
from celery import shared_task
from django.utils import timezone
from django.db.models import Sum
from apps.orders.models import Order
from apps.notifications.models import Notification
from apps.coupons.models import Coupon
from apps.inventory.models import Inventory
from apps.catalog.models import ProductVariant

logger = logging.getLogger(__name__)

@shared_task
def send_order_email(order_id, email_type):
    try:
        order = Order.objects.select_related('user').get(id=order_id)
    except Order.DoesNotExist:
        logger.error(f"Order {order_id} not found for sending email notification")
        return

    subject_map = {
        'order_placed': "Your order has been placed successfully!",
        'order_paid': "Thank you for your payment!",
        'order_cancelled': "Your order has been cancelled.",
        'order_refunded': "Your order refund has been processed."
    }

    body_map = {
        'order_placed': f"Hi {order.user.email},\n\nYour order {order.id} has been received and is pending payment.\nTotal amount: {order.total_amount}\n\nThanks!",
        'order_paid': f"Hi {order.user.email},\n\nWe have received payment for order {order.id}.\nWe will ship it shortly.\n\nThanks!",
        'order_cancelled': f"Hi {order.user.email},\n\nYour order {order.id} has been cancelled successfully. If payment was made, a refund will be initiated.",
        'order_refunded': f"Hi {order.user.email},\n\nWe have successfully refunded your order {order.id}.\nRefunded amount: {order.total_amount}\n\nThanks!"
    }

    subject = subject_map.get(email_type, "Order Status Update")
    body = body_map.get(email_type, f"Hi {order.user.email},\n\nYour order {order.id} status updated to {order.status}.")

    Notification.objects.create(
        user=order.user,
        notification_type=f"email_{email_type}",
        recipient=order.user.email,
        subject=subject,
        body=body,
        status='sent'
    )
    logger.info(f"Notification email_{email_type} sent successfully to {order.user.email}")

@shared_task
def generate_invoice_pdf(order_id):
    try:
        order = Order.objects.get(id=order_id)
    except Order.DoesNotExist:
        return
        
    invoice_content = f"""
    =============== INVOICE ===============
    Invoice ID: INV-{order.id.hex[:8].upper()}
    Order ID: {order.id}
    Date: {order.created_at}
    User: {order.user.email}
    Shipping Address: {order.shipping_address}
    
    Subtotal: {order.subtotal}
    Discount: {order.discount_amount}
    Total Amount: {order.total_amount}
    =======================================
    """
    
    Notification.objects.create(
        user=order.user,
        notification_type="invoice_generation",
        recipient=order.user.email,
        subject="Invoice Generated",
        body=invoice_content,
        status='sent'
    )
    logger.info(f"Mock Invoice PDF generated for order {order.id}")

@shared_task
def check_low_stock_alerts(variant_ids):
    inventories = Inventory.objects.filter(variant_id__in=variant_ids).select_related('variant__product')
    alerts_triggered = []
    
    for inv in inventories:
        if inv.is_low_stock:
            subject = f"Low stock alert: {inv.variant}"
            body = f"The stock level for product '{inv.variant.product.name}' (SKU: {inv.variant.sku}) is currently {inv.stock_quantity}. This is below the threshold of {inv.low_stock_threshold}."
            
            Notification.objects.create(
                notification_type="low_stock_alert",
                recipient="admin@ecommerce.com",
                subject=subject,
                body=body,
                status='sent'
            )
            alerts_triggered.append(str(inv.variant.id))
            logger.warning(f"Low stock alert generated for SKU {inv.variant.sku}")
            
    return alerts_triggered

@shared_task
def expire_coupons():
    now = timezone.now()
    expired_coupons = Coupon.objects.filter(expiry_date__lt=now, active=True)
    count = expired_coupons.update(active=False)
    
    if count > 0:
        logger.info(f"Expired {count} coupons in background job")
    return count

@shared_task
def generate_daily_sales_report():
    today = timezone.now().date()
    orders_today = Order.objects.filter(created_at__date=today)
    
    total_orders = orders_today.count()
    paid_orders = orders_today.filter(payment_status='completed').count()
    revenue = orders_today.filter(payment_status='completed').aggregate(sum_amount=Sum('total_amount'))['sum_amount'] or 0.00
    
    report_body = f"""
    Daily Sales Report - {today}
    
    Total Orders Placed: {total_orders}
    Total Paid Orders: {paid_orders}
    Total Revenue Generated: {revenue}
    """
    
    Notification.objects.create(
        notification_type="daily_sales_report",
        recipient="management@ecommerce.com",
        subject=f"Daily Sales Report - {today}",
        body=report_body,
        status='sent'
    )
    logger.info("Daily sales report generated and logged successfully")
    return {"total_orders": total_orders, "paid_orders": paid_orders, "revenue": float(revenue)}

@shared_task
def cleanup_old_carts():
    logger.info("Cleanup of old guest carts triggered. (Automatically handled if cache backends like Redis expire keys by TTL)")
    return True
