from django.urls import path
from .views import PaymentSubmitView, WebhookPaymentView, RefundView

urlpatterns = [
    path('webhook', WebhookPaymentView.as_view(), name='payment_webhook'),
    path('<uuid:order_id>/pay', PaymentSubmitView.as_view(), name='payment_submit'),
    path('<uuid:order_id>/refund', RefundView.as_view(), name='payment_refund'),
]
