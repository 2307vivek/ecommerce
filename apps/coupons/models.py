from django.db import models
from django.utils import timezone
from apps.common.models import BaseModel

class Coupon(BaseModel):
    DISCOUNT_TYPE_CHOICES = (
        ('flat', 'Flat Amount'),
        ('percentage', 'Percentage'),
    )

    code = models.CharField(max_length=50, unique=True, db_index=True)
    discount_type = models.CharField(max_length=15, choices=DISCOUNT_TYPE_CHOICES, default='flat')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    min_order_value = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    
    active = models.BooleanField(default=True, db_index=True)
    expiry_date = models.DateTimeField(db_index=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    times_used = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.code

    @property
    def is_valid(self):
        if not self.active:
            return False
        if self.expiry_date < timezone.now():
            return False
        if self.usage_limit is not None and self.times_used >= self.usage_limit:
            return False
        return True

    def calculate_discount(self, order_amount):
        if not self.is_valid:
            return 0.00
        if order_amount < self.min_order_value:
            return 0.00
        if self.discount_type == 'percentage':
            discount = (self.discount_value / 100) * order_amount
        else:
            discount = self.discount_value
        return min(discount, order_amount)
