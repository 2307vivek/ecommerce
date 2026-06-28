from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.common.models import BaseModel
from apps.catalog.models import ProductVariant

class Inventory(BaseModel):
    variant = models.OneToOneField(ProductVariant, on_delete=models.CASCADE, related_name='inventory')
    stock_quantity = models.IntegerField(default=0)
    reserved_quantity = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=10)

    class Meta:
        verbose_name_plural = 'inventories'

    def __str__(self):
        return f"Inventory for {self.variant}"

    @property
    def available_quantity(self):
        return max(0, self.stock_quantity - self.reserved_quantity)

    @property
    def is_low_stock(self):
        return self.available_quantity <= self.low_stock_threshold


@receiver(post_save, sender=ProductVariant)
def create_variant_inventory(sender, instance, created, **kwargs):
    if created:
        Inventory.objects.create(variant=instance)
