# E-Commerce Backend System API Documentation & Setup Guide

This document provides comprehensive instructions on setting up, running, and using all features of the E-Commerce Backend application.

---

## 1. Prerequisites
- **Python**: version 3.9 or higher
- **Virtual Environment Tool**: `venv` (standard library)

---

## 2. Setup Instructions

Follow these steps to initialize and build the project on your local machine:

### Step 1: Activate the Virtual Environment
Open a terminal in the project root (`d:\MyProjects\python\ecommerce`) and activate the pre-configured virtual environment:
```powershell
# On Windows (PowerShell)
.\venv\Scripts\Activate.ps1

# On Windows (Command Prompt)
.\venv\Scripts\activate.bat

# On Linux/macOS
source venv/bin/activate
```

### Step 2: Install Dependencies
Ensure all package dependencies are installed inside the virtual environment:
```bash
pip install -r requirements.txt
```

### Step 3: Run Database Migrations
Create and apply all required SQLite database schemas:
```bash
python manage.py makemigrations
python manage.py migrate
```

### Step 4: Create an Admin (Superuser)
Create a store administrator to access the admin panel and run administrative actions (like stock updates or refunds):
```bash
python manage.py createsuperuser
```

### Step 5: Generate Sample Data
Populate the local database with realistic ecommerce demo data:
```bash
python manage.py generate_sample_data
```

The command creates users, categories, brands, products, variants, inventory, coupons, orders, payment transactions, reviews, and notifications. It is additive by default and uses a unique batch label, so running it again creates another sample batch without deleting existing data.

Use custom counts when you need a larger dataset:
```bash
python manage.py generate_sample_data --users 120 --products 260 --orders 450 --reviews 700
```

Generated sample users use this default password:
```text
Password123!
```

You can override it if needed:
```bash
python manage.py generate_sample_data --password "ChangeMe123!"
```


---

## 3. Database & Caching Configurations (.env file)

The project supports a seamless transition from **local SQLite + memory cache** to a **production-ready PostgreSQL + Redis cache** backend by editing the `.env` file located at the root of the project.

### Step 1: Copy the Template
Copy the `.env.example` file to create your own local `.env` file:
```bash
copy .env.example .env
```

### Step 2: Configure PostgreSQL
To switch from SQLite to PostgreSQL:
1. Ensure your PostgreSQL server is running and you have created a database.
2. Edit `.env` to supply the following variables:
   ```env
   DB_NAME=your_database_name
   DB_USER=your_database_user
   DB_PASSWORD=your_database_password
   DB_HOST=localhost
   DB_PORT=5432
   ```
3. Run the migrations to set up the database schemas in PostgreSQL:
   ```bash
   .\venv\Scripts\python manage.py migrate
   ```

### Step 3: Configure Redis (Caching & Celery)
By default, the shopping cart uses local memory cache and Celery tasks run synchronously. To connect a Redis instance for fast carts and asynchronous background processing:
1. Ensure your Redis instance is running (default port `6379`).
2. Edit `.env` to supply the `REDIS_URL`:
   ```env
   REDIS_URL=redis://127.0.0.1:6379/0
   ```
3. When `REDIS_URL` is set, Django automatically switches the `default` cache to Redis, and Celery will run tasks asynchronously using Redis as the broker.

---

## 4. Running the Project

### Running the Development Web Server
Start the Django development server locally:
```bash
python manage.py runserver
```
The application will be accessible at: `http://127.0.0.1:8000/`

### Running the Celery Worker (Background Tasks)
Celery handles background actions (like sending transactional emails, logging stock alerts, and daily sales aggregation). By default, development settings run tasks synchronously using `CELERY_TASK_ALWAYS_EAGER = True`. 

To run Celery asynchronously with Redis:
1. Ensure a local Redis server is running on `127.0.0.1:6379`.
2. Disable `CELERY_TASK_ALWAYS_EAGER` in `config/settings.py`.
3. Start the worker:
   ```bash
   celery -A config worker --loglevel=info
   ```

---

## 5. API Endpoints & Feature Walkthrough

All API endpoints are prefixed with `/api/v1/`.

### 🔐 1. Authentication & RBAC (`/api/v1/auth/`)
Secure JWT tokens are used for authentication. Roles include `admin`, `staff`, and `customer`.

- **Register a New Account**
  - **Endpoint**: `POST /api/v1/auth/register`
  - **Payload**:
    ```json
    {
      "email": "customer@example.com",
      "password": "password123",
      "first_name": "Jane",
      "last_name": "Doe",
      "phone_number": "1234567890"
    }
    ```
- **Login (Generate Tokens)**
  - **Endpoint**: `POST /api/v1/auth/login`
  - **Response**: Returns `access` token, `refresh` token, and basic user info.
- **Refresh JWT Token**
  - **Endpoint**: `POST /api/v1/auth/refresh`
  - **Payload**: `{"refresh": "<refresh_token>"}`
- **Retrieve/Update Profile**
  - **Endpoint**: `GET` / `PUT` / `PATCH` `/api/v1/auth/profile`
  - **Header**: `Authorization: Bearer <access_token>`

---

### 📦 2. Catalog & Product Browsing (`/api/v1/catalog/`)
Browsing categories, brands, and products is public (anyone can access). Creating/editing items requires Admin credentials.

- **Categories**: `GET /api/v1/catalog/categories/`
- **Brands**: `GET /api/v1/catalog/brands/`
- **Products**: `GET /api/v1/catalog/products/`
  - **Searching**: `/api/v1/catalog/products/?search=laptop`
  - **Filtering**: `/api/v1/catalog/products/?min_price=500.00&max_price=1500.00&category_slug=electronics`
  - **Sorting**: `/api/v1/catalog/products/?ordering=-price` (highest price first)
- **Product Details & Variants**: `GET /api/v1/catalog/products/{id}/`
  - Returns product attributes, images, and nested variants along with stock quantities.
- **Update Stock (Admin Only)**
  - **Endpoint**: `POST /api/v1/catalog/products/{id}/update_stock/`
  - **Payload**:
    ```json
    {
      "variant_id": "<variant_uuid>",
      "quantity": 100
    }
    ```

---

### 🛒 3. Shopping Cart (`/api/v1/cart/`)
A fast cache-backed store accessible to both guests (using session headers) and registered users.

- **Guest Sessions**: Retrieve or add items without logging in. The backend will return a unique `X-Guest-Cart-ID` in the response body. Supply this ID as a header (`X-Guest-Cart-ID: <cart_uuid>`) in subsequent calls to maintain state.
- **Get Cart Details**: `GET /api/v1/cart/`
- **Add / Update Cart Item**: `POST /api/v1/cart/items/`
  - **Payload**:
    ```json
    {
      "variant_id": "<variant_uuid>",
      "quantity": 2,
      "replace": false
    }
    ```
  - *Note*: Set `quantity` to a negative integer to decrement, or set `replace: true` to override current quantity.
- **Merge Guest Cart into User Cart (On Login)**
  - **Endpoint**: `POST /api/v1/cart/merge/`
  - **Payload**: `{"guest_cart_id": "<guest_cart_uuid>"}`

---

### 🎟️ 4. Coupon Codes (`/api/v1/coupons/`)
Apply discounts to a subtotal order value before finalizing.

- **Apply Coupon**: `POST /api/v1/coupons/apply`
  - **Payload**:
    ```json
    {
      "code": "SAVE10",
      "order_amount": 1000.00
    }
    ```
  - **Response**: Returns the computed discount value and new total.

---

### 🛍️ 5. Orders & Atomic Checkout (`/api/v1/orders/`)
Atomic, database-locked checkout flow preventing stock over-selling.

- **Submit Order (Checkout)**
  - **Endpoint**: `POST /api/v1/orders/`
  - **Header**: `Authorization: Bearer <access_token>`
  - **Payload**:
    ```json
    {
      "shipping_address": "123 Main St, Tech City",
      "coupon_code": "SAVE10"
    }
    ```
  - **Logic**: Performs lock checks on product inventory. If successful, creates an order and items, locks the stock, applies the coupon, and clears the cart cache in a single atomic transaction.
- **Cancel Order**: `POST /api/v1/orders/{order_id}/cancel/`
  - Cancels a pending order and automatically restores variant stock levels.

---

### 💳 6. Payments & Webhooks (`/api/v1/payments/`)

- **Mock Submit Payment**
  - **Endpoint**: `POST /api/v1/payments/{order_id}/pay`
  - **Payload**:
    ```json
    {
      "card_number": "4111222233334444",
      "expiry": "12/29",
      "cvv": "123"
    }
    ```
  - **Test Card Failure**: If the `card_number` ends in `0000` (e.g. `1111222233330000`), the transaction will fail, updating order statuses.
- **Asynchronous Webhook**
  - **Endpoint**: `POST /api/v1/payments/webhook`
  - **Payload**:
    ```json
    {
      "transaction_id": "<transaction_uuid>",
      "status": "completed"
    }
    ```
- **Admin Refund**
  - **Endpoint**: `POST /api/v1/payments/{order_id}/refund`
  - Refends the completed payment and restores stock back to catalog variants.

---

### ⭐ 7. Product Reviews (`/api/v1/reviews/`)
- **Add Product Review**: `POST /api/v1/reviews/`
  - **Payload**:
    ```json
    {
      "product": "<product_uuid>",
      "rating": 5,
      "comment": "Incredible durability and speed!"
    }
    ```
  - *Constraints*: Unique constraint prevents a user from reviewing a product more than once.

---

### 📈 8. Sales Analytics (`/api/v1/analytics/`)
- **Trending Products**: `GET /api/v1/analytics/trending`
  - Calculates and returns the top 10 bestselling products based on completed order quantities. Falls back to newly listed items if no sales exist.

---

## 6. Verification: Running the Test Suite

We use Django's test framework to execute all integration, boundary, and concurrency safety tests.

Run the test suite:
```bash
python manage.py test
```

To view a detailed run with logs:
```bash
python manage.py test -v 2
```
