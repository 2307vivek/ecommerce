from django.db.models import Sum
from rest_framework import views, permissions
from rest_framework.response import Response
from apps.catalog.models import Product
from apps.catalog.serializers import ProductListSerializer

class TrendingProductsView(views.APIView):
    permission_classes = (permissions.AllowAny,)

    def get(self, request):
        # Fetch products sorted by total quantity sold in completed/paid orders
        trending = Product.objects.annotate(
            sales_count=Sum('variants__order_items__quantity')
        ).filter(
            variants__order_items__order__payment_status='completed'
        ).order_by('-sales_count')[:10]
        
        # If no sales yet, return recently created active products
        if not trending.exists():
            trending = Product.objects.filter(is_active=True).order_by('-created_at')[:10]
            
        serializer = ProductListSerializer(trending, many=True)
        return Response(serializer.data)
