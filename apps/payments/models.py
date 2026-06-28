from django.db import models
from apps.common.models import BaseModel
from apps.orders.models import Order

class Transaction(BaseModel):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    )

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='transactions')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    provider = models.CharField(max_length=50, default='MockGateway')
    transaction_id = models.CharField(max_length=100, unique=True, db_index=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending', db_index=True)
    error_message = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"Transaction {self.transaction_id} - Order {self.order.id} ({self.status})"
