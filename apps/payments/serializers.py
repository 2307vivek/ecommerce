from rest_framework import serializers
from .models import Transaction

class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Transaction
        fields = ('id', 'order', 'amount', 'provider', 'transaction_id', 'status', 'error_message', 'created_at')

class PaymentSubmitSerializer(serializers.Serializer):
    card_number = serializers.CharField(max_length=16, min_length=16)
    expiry = serializers.CharField(max_length=5)
    cvv = serializers.CharField(max_length=3)

class WebhookPaymentSerializer(serializers.Serializer):
    transaction_id = serializers.CharField()
    status = serializers.ChoiceField(choices=['completed', 'failed'])
    error_message = serializers.CharField(required=False, allow_blank=True, allow_null=True)
