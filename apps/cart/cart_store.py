from django.core.cache import cache
from apps.catalog.models import ProductVariant

CART_TIMEOUT = 60 * 60 * 24 * 7  # 7 days

class CartStore:
    @staticmethod
    def _get_key(cart_id):
        return f"cart:{cart_id}"

    @classmethod
    def get_cart_data(cls, cart_id):
        key = cls._get_key(cart_id)
        return cache.get(key, {})

    @classmethod
    def save_cart_data(cls, cart_id, data):
        key = cls._get_key(cart_id)
        cache.set(key, data, CART_TIMEOUT)

    @classmethod
    def get_cart_items(cls, cart_id):
        data = cls.get_cart_data(cart_id)
        if not data:
            return []
            
        variants = ProductVariant.objects.filter(id__in=data.keys()).select_related('product')
        items = []
        for variant in variants:
            qty = data[str(variant.id)]
            items.append({
                'variant': variant,
                'quantity': qty,
                'total_price': variant.final_price * qty
            })
        return items

    @classmethod
    def add_to_cart(cls, cart_id, variant_id, quantity, replace=False):
        variant_id_str = str(variant_id)
        try:
            variant = ProductVariant.objects.get(id=variant_id)
        except ProductVariant.DoesNotExist:
            return False, "Variant not found"

        available = variant.inventory.available_quantity
        data = cls.get_cart_data(cart_id)
        current_qty = data.get(variant_id_str, 0)
        
        new_qty = quantity if replace else current_qty + quantity
        
        if new_qty <= 0:
            if variant_id_str in data:
                del data[variant_id_str]
            cls.save_cart_data(cart_id, data)
            return True, "Item removed"

        if new_qty > available:
            return False, f"Only {available} items are available in stock."

        data[variant_id_str] = new_qty
        cls.save_cart_data(cart_id, data)
        return True, "Item updated"

    @classmethod
    def remove_from_cart(cls, cart_id, variant_id):
        variant_id_str = str(variant_id)
        data = cls.get_cart_data(cart_id)
        if variant_id_str in data:
            del data[variant_id_str]
            cls.save_cart_data(cart_id, data)
            return True
        return False

    @classmethod
    def clear(cls, cart_id):
        key = cls._get_key(cart_id)
        cache.delete(key)

    @classmethod
    def merge_carts(cls, guest_cart_id, user_cart_id):
        guest_data = cls.get_cart_data(guest_cart_id)
        if not guest_data:
            return

        user_data = cls.get_cart_data(user_cart_id)
        for variant_id, qty in guest_data.items():
            # Check inventory before merging
            try:
                variant = ProductVariant.objects.get(id=variant_id)
                available = variant.inventory.available_quantity
                current_user_qty = user_data.get(variant_id, 0)
                new_qty = min(available, current_user_qty + qty)
                if new_qty > 0:
                    user_data[variant_id] = new_qty
            except ProductVariant.DoesNotExist:
                continue

        cls.save_cart_data(user_cart_id, user_data)
        cls.clear(guest_cart_id)
