from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal
import uuid
import os

User = get_user_model()


def payment_proof_upload_path(instance, filename):
    """Generate upload path for payment proofs"""
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4().hex}.{ext}"
    return f"payment-proofs/{instance.order.order_number}/{filename}"


class Address(models.Model):
    """Delivery addresses"""
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    title = models.CharField(max_length=100, help_text='Ev, İş, vb.')
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    phone = models.CharField(max_length=20)
    city = models.ForeignKey('common.City', on_delete=models.PROTECT)
    district = models.CharField(max_length=100)
    address_line = models.TextField()
    postal_code = models.CharField(max_length=10, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-is_default', '-created_at']
        indexes = [
            models.Index(fields=['user', 'is_default']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.first_name} {self.last_name}"
    
    def save(self, *args, **kwargs):
        # If this is set as default, remove default flag from others
        if self.is_default:
            Address.objects.filter(
                user=self.user,
                is_default=True
            ).exclude(id=self.id).update(is_default=False)
        
        super().save(*args, **kwargs)
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    def get_full_address(self):
        return f"{self.address_line}, {self.district}, {self.city.name} {self.postal_code}".strip()


class Order(models.Model):
    """Customer orders"""
    
    STATUS_CHOICES = [
        ('PENDING_PAYMENT', 'Ödeme Bekleniyor'),
        ('UNDER_REVIEW', 'İnceleme Aşamasında'),
        ('PREPARING', 'Hazırlanıyor'),
        ('SHIPPED', 'Kargoda'),
        ('COMPLETED', 'Tamamlandı'),
        ('CANCELLED', 'İptal Edildi'),
    ]
    
    PAYMENT_METHODS = [
        ('IBAN', 'IBAN/Banka Havalesi'),
        ('CRYPTO_BTC', 'Bitcoin'),
        ('CRYPTO_ETH', 'Ethereum'),
        ('CRYPTO_USDT', 'USDT'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_number = models.CharField(max_length=20, unique=True, blank=True)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='orders')
    
    # Address information (snapshot)
    delivery_address = models.JSONField(help_text='Address snapshot at order time')
    
    # Order details
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING_PAYMENT')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS)
    
    # Pricing
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    coupon_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    
    # Coupon information
    coupon = models.ForeignKey('catalog.Coupon', on_delete=models.SET_NULL, null=True, blank=True)
    coupon_code = models.CharField(max_length=50, blank=True)
    
    # Shipping
    tracking_number = models.CharField(max_length=100, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    
    # Notes
    customer_notes = models.TextField(blank=True)
    admin_notes = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['order_number']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"Order {self.order_number}"
    
    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = self.generate_order_number()
        super().save(*args, **kwargs)
    
    def generate_order_number(self):
        """Generate unique order number"""
        import random
        import string
        
        timestamp = timezone.now().strftime('%Y%m%d')
        random_part = ''.join(random.choices(string.digits, k=4))
        return f"ORD{timestamp}{random_part}"
    
    def get_status_display_class(self):
        """Get CSS class for status"""
        status_classes = {
            'PENDING_PAYMENT': 'warning',
            'UNDER_REVIEW': 'info',
            'PREPARING': 'primary',
            'SHIPPED': 'success',
            'COMPLETED': 'success',
            'CANCELLED': 'danger',
        }
        return status_classes.get(self.status, 'secondary')
    
    def can_cancel(self):
        """Check if order can be cancelled"""
        return self.status in ['PENDING_PAYMENT', 'UNDER_REVIEW']
    
    def can_upload_payment_proof(self):
        """Check if payment proof can be uploaded"""
        return self.status == 'PENDING_PAYMENT'
    
    def get_delivery_address(self):
        """Get formatted delivery address"""
        addr = self.delivery_address
        return f"{addr['first_name']} {addr['last_name']}\n{addr['phone']}\n{addr['address_line']}\n{addr['district']}, {addr['city']} {addr.get('postal_code', '')}"


class OrderItem(models.Model):
    """Items in an order"""
    
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product_id = models.UUIDField()  # Store product ID for reference
    product_name = models.CharField(max_length=200)
    product_sku = models.CharField(max_length=50)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Product snapshot
    product_data = models.JSONField(help_text='Product details at order time')
    
    class Meta:
        indexes = [
            models.Index(fields=['order']),
            models.Index(fields=['product_id']),
        ]
    
    def __str__(self):
        return f"{self.product_name} x{self.quantity}"
    
    def get_unit_price_display(self):
        return f"{self.unit_price:,.2f} ₺"
    
    def get_total_price_display(self):
        return f"{self.total_price:,.2f} ₺"


class PaymentProof(models.Model):
    """Payment proof uploads"""
    
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment_proof')
    file = models.FileField(upload_to=payment_proof_upload_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    is_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['order']),
            models.Index(fields=['is_approved']),
        ]
    
    def __str__(self):
        return f"Payment proof for {self.order.order_number}"
    
    @property
    def file_extension(self):
        return os.path.splitext(self.file.name)[1].lower()
    
    @property
    def is_image(self):
        return self.file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.webp']
    
    @property
    def is_pdf(self):
        return self.file_extension == '.pdf'


class OrderStatusHistory(models.Model):
    """Track order status changes"""
    
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES, blank=True)
    new_status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.order.order_number}: {self.old_status} → {self.new_status}"


class PaymentInformation(models.Model):
    """Payment information for different methods"""
    
    payment_method = models.CharField(max_length=20, choices=Order.PAYMENT_METHODS, unique=True)
    title = models.CharField(max_length=100)
    description = models.TextField()
    account_info = models.JSONField(help_text='Account details (IBAN, wallet address, etc.)')
    qr_code = models.ImageField(upload_to='payment-qr/', blank=True, null=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    
    class Meta:
        ordering = ['sort_order', 'title']
    
    def __str__(self):
        return self.title