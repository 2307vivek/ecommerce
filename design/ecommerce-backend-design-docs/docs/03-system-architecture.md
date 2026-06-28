# System Architecture

```
Client
  |
Nginx
  |
Gunicorn
  |
Django REST API
 |     |      |
Postgres Redis Celery
```

## Django Apps
- accounts
- catalog
- inventory
- cart
- orders
- payments
- coupons
- reviews
- notifications
- analytics
- common
