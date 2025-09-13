from rest_framework import serializers
from .models import Order, OrderItem, Address, PaymentProof


class AddressSerializer(serializers.ModelSerializer):
    """Address serializer"""
    
    full_name = serializers.CharField(source='get_full_name', read_only=True)
    full_address = serializers.CharField(source='get_full_address', read_only=True)
    
    class Meta:
        model = Address
        fields = [
            'id', 'title', 'first_name', 'last_name', 'full_name',
            'phone', 'city', 'district', 'address_line', 'postal_code',
            'full_address', 'is_default'
        ]
        read_only_fields = ['id']


class OrderItemSerializer(serializers.ModelSerializer):
    """Order item serializer"""
    
    unit_price_display = serializers.CharField(source='get_unit_price_display', read_only=True)
    total_price_display = serializers.CharField(source='get_total_price_display', read_only=True)
    
    class Meta:
        model = OrderItem
        fields = [
            'id', 'product_id', 'product_name', 'product_sku',
            'unit_price', 'unit_price_display', 'quantity', 
            'total_price', 'total_price_display', 'product_data'
        ]
        read_only_fields = ['id']


class PaymentProofSerializer(serializers.ModelSerializer):
    """Payment proof serializer"""
    
    class Meta:
        model = PaymentProof
        fields = [
            'id', 'file', 'uploaded_at', 'is_approved', 
            'approved_at', 'rejection_reason'
        ]
        read_only_fields = ['id', 'uploaded_at', 'is_approved', 'approved_at']


class OrderListSerializer(serializers.ModelSerializer):
    """Order list serializer (minimal fields)"""
    
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    status_class = serializers.CharField(source='get_status_display_class', read_only=True)
    item_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'status', 'status_display', 'status_class',
            'total', 'item_count', 'created_at'
        ]
        read_only_fields = ['id']
    
    def get_item_count(self, obj):
        return obj.items.count()


class OrderDetailSerializer(serializers.ModelSerializer):
    """Order detail serializer (full fields)"""
    
    items = OrderItemSerializer(many=True, read_only=True)
    payment_proof = PaymentProofSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    status_class = serializers.CharField(source='get_status_display_class', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)
    can_upload_proof = serializers.CharField(source='can_upload_payment_proof', read_only=True)
    delivery_address_formatted = serializers.CharField(source='get_delivery_address', read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'status', 'status_display', 'status_class',
            'payment_method', 'payment_method_display', 'delivery_address',
            'delivery_address_formatted', 'subtotal', 'coupon_discount',
            'shipping_cost', 'total', 'coupon_code', 'tracking_number',
            'customer_notes', 'items', 'payment_proof', 'can_cancel',
            'can_upload_proof', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id']