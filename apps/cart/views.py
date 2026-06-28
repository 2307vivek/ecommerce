import uuid
from rest_framework import viewsets, permissions, status
from rest_framework.views import APIView
from rest_framework.response import Response
from .cart_store import CartStore
from .serializers import CartAddSerializer, CartItemSerializer, CartMergeSerializer, CartResponseSerializer

class CartView(APIView):
    permission_classes = (permissions.AllowAny,)

    def _get_cart_id_info(self, request):
        is_new = False
        if request.user.is_authenticated:
            cart_id = str(request.user.id)
        else:
            cart_id = request.META.get('HTTP_X_GUEST_CART_ID') or request.query_params.get('guest_cart_id')
            if not cart_id:
                cart_id = str(uuid.uuid4())
                is_new = True
        return cart_id, is_new

    def get(self, request):
        cart_id, is_new = self._get_cart_id_info(request)
        items = CartStore.get_cart_items(cart_id)
        grand_total = sum(item['total_price'] for item in items)
        
        data = {
            'cart_id': cart_id,
            'items': CartItemSerializer(items, many=True).data,
            'grand_total': grand_total
        }
        response = Response(data)
        if is_new:
            response['X-Guest-Cart-ID'] = cart_id
        return response

    def post(self, request):
        cart_id, is_new = self._get_cart_id_info(request)
        serializer = CartAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        variant_id = serializer.validated_data['variant_id']
        quantity = serializer.validated_data['quantity']
        replace = serializer.validated_data['replace']
        
        success, message = CartStore.add_to_cart(cart_id, variant_id, quantity, replace)
        if not success:
            return Response({"error": message}, status=status.HTTP_400_BAD_REQUEST)
            
        items = CartStore.get_cart_items(cart_id)
        grand_total = sum(item['total_price'] for item in items)
        
        response_data = {
            'cart_id': cart_id,
            'message': message,
            'items': CartItemSerializer(items, many=True).data,
            'grand_total': grand_total
        }
        response = Response(response_data)
        if is_new:
            response['X-Guest-Cart-ID'] = cart_id
        return response

    def delete(self, request):
        cart_id, _ = self._get_cart_id_info(request)
        variant_id = request.data.get('variant_id')
        
        if variant_id:
            success = CartStore.remove_from_cart(cart_id, variant_id)
            if not success:
                return Response({"error": "Item not in cart"}, status=status.HTTP_404_NOT_FOUND)
            msg = "Item removed"
        else:
            CartStore.clear(cart_id)
            msg = "Cart cleared"
            
        items = CartStore.get_cart_items(cart_id)
        grand_total = sum(item['total_price'] for item in items)
        
        return Response({
            'cart_id': cart_id,
            'message': msg,
            'items': CartItemSerializer(items, many=True).data,
            'grand_total': grand_total
        })

class CartMergeView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def post(self, request):
        serializer = CartMergeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        guest_cart_id = str(serializer.validated_data['guest_cart_id'])
        user_cart_id = str(request.user.id)
        
        CartStore.merge_carts(guest_cart_id, user_cart_id)
        
        items = CartStore.get_cart_items(user_cart_id)
        grand_total = sum(item['total_price'] for item in items)
        
        return Response({
            'cart_id': user_cart_id,
            'message': "Carts merged successfully",
            'items': CartItemSerializer(items, many=True).data,
            'grand_total': grand_total
        })
