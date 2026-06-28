import django_filters
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.common.permissions import IsAdminOrReadOnly
from .models import Category, Brand, Product, ProductImage, ProductVariant
from .serializers import (
    CategorySerializer, BrandSerializer, ProductImageSerializer,
    ProductVariantSerializer, ProductListSerializer, ProductDetailSerializer
)
from apps.inventory.models import Inventory

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = (IsAdminOrReadOnly,)
    filterset_fields = ('parent',)
    search_fields = ('name', 'description')

class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    permission_classes = (IsAdminOrReadOnly,)
    search_fields = ('name', 'description')

class ProductFilter(django_filters.FilterSet):
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr='lte')
    category_slug = django_filters.CharFilter(field_name="category__slug")
    brand_slug = django_filters.CharFilter(field_name="brand__slug")

    class Meta:
        model = Product
        fields = ['category', 'brand', 'min_price', 'max_price', 'category_slug', 'brand_slug']

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all().prefetch_related('images', 'variants')
    permission_classes = (IsAdminOrReadOnly,)
    filterset_class = ProductFilter
    search_fields = ('name', 'description', 'category__name', 'brand__name')
    ordering_fields = ('price', 'created_at')
    ordering = ('-created_at',)

    def get_serializer_class(self):
        if self.action in ['list']:
            return ProductListSerializer
        return ProductDetailSerializer

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAdminUser])
    def update_stock(self, request, pk=None):
        """Admin endpoint to update variant stock"""
        product = self.get_object()
        variant_id = request.data.get('variant_id')
        quantity = request.data.get('quantity')
        
        if not variant_id or quantity is None:
            return Response(
                {"error": "variant_id and quantity are required"},
                status=status.HTTP_400_BAD_REQUEST
            )
            
        try:
            variant = product.variants.get(id=variant_id)
            inventory = variant.inventory
            inventory.stock_quantity = int(quantity)
            inventory.save()
            return Response(ProductVariantSerializer(variant).data)
        except ProductVariant.DoesNotExist:
            return Response({"error": "Variant not found"}, status=status.HTTP_404_NOT_FOUND)
        except ValueError:
            return Response({"error": "Invalid quantity"}, status=status.HTTP_400_BAD_REQUEST)
