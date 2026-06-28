from rest_framework import views, permissions, status, viewsets
from rest_framework.response import Response
from .models import Coupon
from .serializers import CouponSerializer, CouponApplySerializer
from apps.common.permissions import IsAdminOrReadOnly

class CouponViewSet(viewsets.ModelViewSet):
    queryset = Coupon.objects.all()
    serializer_class = CouponSerializer
    permission_classes = (IsAdminOrReadOnly,)
    search_fields = ('code',)

class CouponApplyView(views.APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = CouponApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        code = serializer.validated_data['code']
        order_amount = serializer.validated_data['order_amount']
        
        try:
            coupon = Coupon.objects.get(code__iexact=code)
        except Coupon.DoesNotExist:
            return Response({"error": "Coupon not found"}, status=status.HTTP_404_NOT_FOUND)
            
        if not coupon.is_valid:
            return Response({"error": "Coupon is expired or fully used"}, status=status.HTTP_400_BAD_REQUEST)
            
        if order_amount < coupon.min_order_value:
            return Response({
                "error": f"Minimum order value of {coupon.min_order_value} required for this coupon"
            }, status=status.HTTP_400_BAD_REQUEST)
            
        discount = coupon.calculate_discount(order_amount)
        return Response({
            "code": coupon.code,
            "discount": discount,
            "discount_type": coupon.discount_type,
            "discount_value": coupon.discount_value,
            "new_total": order_amount - discount
        })
