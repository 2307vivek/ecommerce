import random
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.catalog.models import Brand, Category, Product, ProductImage, ProductVariant
from apps.coupons.models import Coupon
from apps.inventory.models import Inventory
from apps.notifications.models import Notification
from apps.orders.models import Order, OrderItem
from apps.payments.models import Transaction
from apps.reviews.models import Review


User = get_user_model()
MONEY = Decimal("0.01")


FIRST_NAMES = [
    "Aarav", "Aisha", "Arjun", "Diya", "Ishaan", "Kavya", "Meera", "Neha",
    "Rohan", "Saanvi", "Vihaan", "Zara", "Emma", "Liam", "Mia", "Noah",
    "Olivia", "Sophia", "Lucas", "Ethan",
]
LAST_NAMES = [
    "Sharma", "Patel", "Gupta", "Singh", "Nair", "Reddy", "Khan", "Mehta",
    "Brown", "Johnson", "Miller", "Wilson", "Davis", "Clark", "Lewis",
]
ROOT_CATEGORIES = {
    "Electronics": ["Smartphones", "Laptops", "Audio", "Cameras", "Gaming"],
    "Fashion": ["Men", "Women", "Footwear", "Accessories", "Activewear"],
    "Home": ["Kitchen", "Furniture", "Decor", "Bedding", "Storage"],
    "Beauty": ["Skincare", "Haircare", "Fragrance", "Makeup"],
    "Sports": ["Fitness", "Outdoor", "Cycling", "Team Sports"],
    "Books": ["Fiction", "Business", "Technology", "Children"],
}
BRANDS = [
    "Nova", "UrbanLeaf", "Apex", "Zenith", "BluePeak", "CasaCraft", "Pulse",
    "Threadly", "Lumina", "Stride", "Nimbus", "EverFit", "FreshGlow",
    "ByteWorks", "StoneHill", "Orbit", "Vivid", "NorthStar", "KindleNest",
    "PureForm",
]
PRODUCT_NOUNS = {
    "Smartphones": ["Phone", "Mobile", "Handset"],
    "Laptops": ["Laptop", "Notebook", "Ultrabook"],
    "Audio": ["Headphones", "Speaker", "Earbuds"],
    "Cameras": ["Camera", "Action Camera", "Lens Kit"],
    "Gaming": ["Controller", "Console", "Gaming Mouse"],
    "Men": ["Shirt", "Jacket", "Chinos"],
    "Women": ["Dress", "Top", "Kurta"],
    "Footwear": ["Sneakers", "Sandals", "Running Shoes"],
    "Accessories": ["Watch", "Backpack", "Wallet"],
    "Activewear": ["Track Pants", "Training Tee", "Yoga Set"],
    "Kitchen": ["Cookware Set", "Mixer", "Coffee Maker"],
    "Furniture": ["Chair", "Desk", "Bookshelf"],
    "Decor": ["Lamp", "Wall Art", "Vase"],
    "Bedding": ["Comforter", "Pillow", "Sheet Set"],
    "Storage": ["Organizer", "Cabinet", "Basket"],
    "Skincare": ["Face Serum", "Moisturizer", "Sunscreen"],
    "Haircare": ["Shampoo", "Conditioner", "Hair Oil"],
    "Fragrance": ["Perfume", "Body Mist", "Cologne"],
    "Makeup": ["Lipstick", "Foundation", "Mascara"],
    "Fitness": ["Dumbbell Set", "Resistance Bands", "Treadmill"],
    "Outdoor": ["Tent", "Bottle", "Hiking Pack"],
    "Cycling": ["Helmet", "Gloves", "Bike Light"],
    "Team Sports": ["Football", "Cricket Bat", "Jersey"],
    "Fiction": ["Novel", "Story Collection", "Paperback"],
    "Business": ["Strategy Book", "Planner", "Case Study"],
    "Technology": ["Programming Book", "AI Handbook", "Cloud Guide"],
    "Children": ["Picture Book", "Activity Book", "Puzzle Book"],
}
ADJECTIVES = [
    "Essential", "Premium", "Classic", "Compact", "Pro", "Eco", "Everyday",
    "Signature", "Advanced", "Comfort", "Studio", "Travel", "Smart", "Elite",
]
REVIEW_COMMENTS = [
    "Great value for the price and arrived in good condition.",
    "Quality feels solid after a few days of use.",
    "Looks exactly like the photos and performs as expected.",
    "Bought this as a gift and it was very well received.",
    "Packaging was neat and delivery was quick.",
    "Good product, though I wish there were more color options.",
    "Easy to use and better than expected.",
    "Would recommend this for everyday use.",
]
STREETS = ["MG Road", "Park Street", "Brigade Road", "Linking Road", "Main Street", "Market Lane"]
CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai", "Kolkata", "Ahmedabad"]


def money(value):
    return Decimal(value).quantize(MONEY, rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = "Generate realistic sample data for the ecommerce project."

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=80)
        parser.add_argument("--products", type=int, default=180)
        parser.add_argument("--orders", type=int, default=250)
        parser.add_argument("--reviews", type=int, default=350)
        parser.add_argument("--password", default="Password123!")
        parser.add_argument(
            "--batch",
            default=None,
            help="Optional label used in generated unique values.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        batch = options["batch"] or timezone.now().strftime("%Y%m%d%H%M%S")
        random.seed(batch)

        self.stdout.write(f"Generating sample data batch {batch}...")

        categories = self.create_categories(batch)
        brands = self.create_brands(batch)
        users = self.create_users(options["users"], options["password"], batch)
        coupons = self.create_coupons(batch)
        products, variants = self.create_products(options["products"], categories, brands, batch)
        orders = self.create_orders(options["orders"], users, variants, coupons)
        reviews = self.create_reviews(options["reviews"], users, products)
        notifications = self.create_notifications(users, orders)

        self.stdout.write(self.style.SUCCESS("Sample data generation complete."))
        self.stdout.write(f"Users: {len(users)}")
        self.stdout.write(f"Categories: {len(categories)}")
        self.stdout.write(f"Brands: {len(brands)}")
        self.stdout.write(f"Products: {len(products)}")
        self.stdout.write(f"Variants: {len(variants)}")
        self.stdout.write(f"Coupons: {len(coupons)}")
        self.stdout.write(f"Orders: {len(orders)}")
        self.stdout.write(f"Reviews: {len(reviews)}")
        self.stdout.write(f"Notifications: {len(notifications)}")
        self.stdout.write(f"Sample customer password: {options['password']}")

    def create_categories(self, batch):
        categories = []
        for root_name, child_names in ROOT_CATEGORIES.items():
            root, _ = Category.objects.get_or_create(
                slug=f"{slugify(root_name)}-{batch}",
                defaults={
                    "name": f"{root_name} {batch}",
                    "description": f"Sample {root_name.lower()} department.",
                },
            )
            categories.append(root)
            for child_name in child_names:
                child, _ = Category.objects.get_or_create(
                    slug=f"{slugify(root_name)}-{slugify(child_name)}-{batch}",
                    defaults={
                        "name": child_name,
                        "parent": root,
                        "description": f"Curated {child_name.lower()} products.",
                    },
                )
                categories.append(child)
        return categories

    def create_brands(self, batch):
        brands = []
        for name in BRANDS:
            brand, _ = Brand.objects.get_or_create(
                slug=f"{slugify(name)}-{batch}",
                defaults={
                    "name": f"{name} {batch}",
                    "description": f"{name} sample brand profile.",
                },
            )
            brands.append(brand)
        return brands

    def create_users(self, count, password, batch):
        users = []
        staff_count = max(2, count // 20)
        for index in range(count):
            first_name = random.choice(FIRST_NAMES)
            last_name = random.choice(LAST_NAMES)
            role = "staff" if index < staff_count else "customer"
            user = User.objects.create_user(
                email=f"{first_name.lower()}.{last_name.lower()}.{batch}.{index + 1}@example.com",
                password=password,
                first_name=first_name,
                last_name=last_name,
                phone_number=f"9{random.randint(100000000, 999999999)}",
                role=role,
                is_staff=role == "staff",
            )
            users.append(user)
        return users

    def create_coupons(self, batch):
        now = timezone.now()
        coupon_specs = [
            ("SAVE10", "percentage", "10.00", "500.00", 500),
            ("WELCOME15", "percentage", "15.00", "1000.00", 250),
            ("FLAT200", "flat", "200.00", "1500.00", 300),
            ("FREESHIP", "flat", "99.00", "299.00", 1000),
            ("BIGDEAL25", "percentage", "25.00", "3500.00", 100),
            ("WEEKEND500", "flat", "500.00", "5000.00", 75),
        ]
        coupons = []
        for code, discount_type, discount_value, min_order_value, usage_limit in coupon_specs:
            coupon, _ = Coupon.objects.get_or_create(
                code=f"{code}-{batch}",
                defaults={
                    "discount_type": discount_type,
                    "discount_value": money(discount_value),
                    "min_order_value": money(min_order_value),
                    "expiry_date": now + timezone.timedelta(days=random.randint(30, 180)),
                    "usage_limit": usage_limit,
                },
            )
            coupons.append(coupon)
        return coupons

    def create_products(self, count, categories, brands, batch):
        leaf_categories = [category for category in categories if category.parent_id]
        products = []
        variants = []
        for index in range(count):
            category = random.choice(leaf_categories)
            brand = random.choice(brands)
            noun = random.choice(PRODUCT_NOUNS.get(category.name, ["Product"]))
            adjective = random.choice(ADJECTIVES)
            model_number = random.randint(100, 999)
            name = f"{brand.name.split()[0]} {adjective} {noun} {model_number}"
            base_price = money(random.randint(299, 89999) + random.choice([0, 0.49, 0.99]))
            discount_price = None
            if random.random() < 0.35:
                discount_price = money(base_price * Decimal(random.uniform(0.70, 0.92)))

            product = Product.objects.create(
                category=category,
                brand=brand,
                name=f"{name} {batch}-{index + 1}",
                slug=f"{slugify(name)}-{batch}-{index + 1}",
                description=(
                    f"{adjective} {noun.lower()} from {brand.name}. Built for sample "
                    f"catalog browsing, filtering, search, carts, and checkout flows."
                ),
                price=base_price,
                discount_price=discount_price,
                is_active=random.random() > 0.04,
            )
            products.append(product)
            ProductImage.objects.create(
                product=product,
                alt_text=f"{product.name} product image",
                is_feature=True,
            )

            for variant_index, variant_name in enumerate(self.variant_names(category.name), start=1):
                price_override = None
                if random.random() < 0.25:
                    price_override = money(base_price + Decimal(random.randint(-200, 1200)))
                    price_override = max(price_override, money("99.00"))
                variant = ProductVariant.objects.create(
                    product=product,
                    name=variant_name,
                    sku=f"SKU-{batch}-{index + 1:04d}-{variant_index}",
                    price=price_override,
                )
                inventory = variant.inventory
                inventory.stock_quantity = random.randint(25, 350)
                inventory.reserved_quantity = random.randint(0, min(12, inventory.stock_quantity // 5))
                inventory.low_stock_threshold = random.randint(5, 20)
                inventory.save(update_fields=["stock_quantity", "reserved_quantity", "low_stock_threshold", "updated_at"])
                variants.append(variant)
        return products, variants

    def variant_names(self, category_name):
        if category_name in {"Men", "Women", "Footwear", "Activewear"}:
            color = random.choice(["Black", "Blue", "Green", "White", "Maroon"])
            return [f"Size: {size}, Color: {color}" for size in ["S", "M", "L"]]
        if category_name in {"Smartphones", "Laptops", "Audio", "Gaming"}:
            color = random.choice(["Graphite", "Silver", "Blue", "Black"])
            return [f"{storage}, Color: {color}" for storage in ["64GB", "128GB", "256GB"]]
        if category_name in {"Books", "Fiction", "Business", "Technology", "Children"}:
            return ["Paperback", "Hardcover", "Ebook"]
        return ["Standard", "Deluxe", "Family Pack"]

    def create_orders(self, count, users, variants, coupons):
        orders = []
        statuses = ["pending", "paid", "shipped", "cancelled"]
        for _ in range(count):
            user = random.choice([user for user in users if user.role == "customer"])
            selected_variants = random.sample(variants, random.randint(1, min(5, len(variants))))
            line_items = []
            subtotal = money("0.00")
            for variant in selected_variants:
                quantity = random.randint(1, 4)
                price = money(variant.final_price)
                subtotal += money(price * quantity)
                line_items.append((variant, quantity, price))

            coupon = random.choice(coupons) if random.random() < 0.35 else None
            discount = money(coupon.calculate_discount(subtotal)) if coupon else money("0.00")
            total = max(money("0.00"), money(subtotal - discount))
            status = random.choices(statuses, weights=[20, 35, 35, 10], k=1)[0]
            payment_status = {
                "pending": "pending",
                "paid": "completed",
                "shipped": "completed",
                "cancelled": random.choice(["failed", "refunded", "pending"]),
            }[status]

            order = Order.objects.create(
                user=user,
                status=status,
                payment_status=payment_status,
                coupon=coupon,
                shipping_address=self.random_address(),
                subtotal=subtotal,
                discount_amount=discount,
                total_amount=total,
            )
            for variant, quantity, price in line_items:
                OrderItem.objects.create(order=order, variant=variant, quantity=quantity, price=price)
            if coupon:
                coupon.times_used += 1
                coupon.save(update_fields=["times_used", "updated_at"])

            self.create_transaction(order, payment_status)
            orders.append(order)
        return orders

    def create_transaction(self, order, payment_status):
        if payment_status == "pending" and random.random() < 0.50:
            return
        status = payment_status if payment_status in {"completed", "failed", "refunded"} else "pending"
        Transaction.objects.create(
            order=order,
            amount=order.total_amount,
            provider=random.choice(["MockGateway", "StripeMock", "RazorMock"]),
            transaction_id=f"txn_{order.id.hex[:16]}_{random.randint(1000, 9999)}",
            status=status,
            error_message="Card authorization failed." if status == "failed" else None,
        )

    def create_reviews(self, count, users, products):
        customers = [user for user in users if user.role == "customer"]
        used_pairs = set()
        reviews = []
        max_reviews = min(count, len(customers) * len(products))
        while len(reviews) < max_reviews:
            user = random.choice(customers)
            product = random.choice(products)
            pair = (user.id, product.id)
            if pair in used_pairs:
                continue
            used_pairs.add(pair)
            reviews.append(
                Review.objects.create(
                    product=product,
                    user=user,
                    rating=random.choices([1, 2, 3, 4, 5], weights=[2, 4, 14, 38, 42], k=1)[0],
                    comment=random.choice(REVIEW_COMMENTS),
                )
            )
        return reviews

    def create_notifications(self, users, orders):
        notifications = []
        for order in random.sample(orders, min(len(orders), 120)):
            notifications.append(
                Notification.objects.create(
                    user=order.user,
                    notification_type="email_order_update",
                    recipient=order.user.email,
                    subject=f"Order {order.id} is {order.status}",
                    body=f"Your order total is {order.total_amount} and status is {order.status}.",
                    status=random.choices(["sent", "pending", "failed"], weights=[82, 14, 4], k=1)[0],
                    error_message="Mailbox unavailable." if random.random() < 0.04 else None,
                )
            )
        for user in random.sample(users, min(len(users), 40)):
            notifications.append(
                Notification.objects.create(
                    user=user,
                    notification_type="marketing_email",
                    recipient=user.email,
                    subject="Fresh sample deals are waiting",
                    body="Browse new arrivals and sample coupons in the demo store.",
                    status=random.choice(["sent", "pending"]),
                )
            )
        return notifications

    def random_address(self):
        return (
            f"{random.randint(10, 999)}, {random.choice(STREETS)}, "
            f"{random.choice(CITIES)} {random.randint(100000, 999999)}, India"
        )
