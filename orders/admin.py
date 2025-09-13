from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from .models import Address, Order, OrderItem, PaymentProof, OrderStatusHistory, PaymentInformation


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ['product_id', 'product_name', 'product_sku', 'unit_price', 'quantity', 'total_price']
    
    def has_add_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ['old_status', 'new_status', 'changed_by', 'notes', 'created_at']
    
    def has_add_permission(self, request, obj=None):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'order_number', 'user', 'status', 'total', 'payment_method', 
        'created_at', 'payment_proof_status'
    ]
    list_filter = ['status', 'payment_method', 'created_at']
    search_fields = ['order_number', 'user__nickname']
    readonly_fields = [
        'order_number', 'user', 'delivery_address', 'subtotal', 
        'coupon_discount', 'total', 'created_at', 'updated_at'
    ]
    inlines = [OrderItemInline, OrderStatusHistoryInline]
    
    fieldsets = (
        (None, {
            'fields': ('order_number', 'user', 'status', 'payment_method')
        }),
        ('Address', {
            'fields': ('delivery_address',),
        }),
        ('Pricing', {
            'fields': ('subtotal', 'coupon_discount', 'shipping_cost', 'total'),
        }),
        ('Coupon', {
            'fields': ('coupon', 'coupon_code'),
            'classes': ('collapse',)
        }),
        ('Shipping', {
            'fields': ('tracking_number', 'shipped_at'),
        }),
        ('Notes', {
            'fields': ('customer_notes', 'admin_notes'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def payment_proof_status(self, obj):
        try:
            proof = obj.payment_proof
            if proof.is_approved:
                return format_html('<span class="badge bg-success">Onaylandı</span>')
            else:
                return format_html('<span class="badge bg-warning">Beklemede</span>')
        except PaymentProof.DoesNotExist:
            return format_html('<span class="badge bg-secondary">Yüklenmedi</span>')
    payment_proof_status.short_description = 'Payment Proof'
    
    def save_model(self, request, obj, form, change):
        if change and 'status' in form.changed_data:
            # Track who changed the status
            OrderStatusHistory.objects.create(
                order=obj,
                old_status=form.initial.get('status'),
                new_status=obj.status,
                changed_by=request.user,
                notes=f'Status changed by admin: {request.user.nickname}'
            )
            
            # Log status change
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='ORDER_STATUS_CHANGE',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'Order {obj.order_number} status changed to {obj.get_status_display()}',
                content_object=obj
            )
        
        super().save_model(request, obj, form, change)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'get_full_name', 'city', 'is_default', 'created_at']
    list_filter = ['is_default', 'city', 'created_at']
    search_fields = ['user__nickname', 'first_name', 'last_name', 'phone']
    readonly_fields = ['created_at', 'updated_at']
    
    def get_full_name(self, obj):
        return obj.get_full_name()
    get_full_name.short_description = 'Full Name'


@admin.register(PaymentProof)
class PaymentProofAdmin(admin.ModelAdmin):
    list_display = ['order', 'uploaded_at', 'is_approved', 'approved_by', 'file_preview']
    list_filter = ['is_approved', 'uploaded_at']
    search_fields = ['order__order_number', 'order__user__nickname']
    readonly_fields = ['order', 'uploaded_at', 'file_preview']
    
    fieldsets = (
        (None, {
            'fields': ('order', 'file', 'file_preview', 'uploaded_at')
        }),
        ('Approval', {
            'fields': ('is_approved', 'approved_by', 'approved_at', 'rejection_reason')
        }),
    )
    
    def file_preview(self, obj):
        if obj.is_image:
            return format_html(
                '<img src="{}" style="max-height: 100px; max-width: 200px;" />',
                obj.file.url
            )
        elif obj.is_pdf:
            return format_html(
                '<a href="{}" target="_blank"><i class="fas fa-file-pdf"></i> PDF dosyasını görüntüle</a>',
                obj.file.url
            )
        else:
            return format_html(
                '<a href="{}" target="_blank">Dosyayı indir</a>',
                obj.file.url
            )
    file_preview.short_description = 'Preview'
    
    def save_model(self, request, obj, form, change):
        if change and 'is_approved' in form.changed_data:
            if obj.is_approved:
                obj.approved_by = request.user
                obj.approved_at = timezone.now()
                
                # Update order status
                if obj.order.status == 'UNDER_REVIEW':
                    obj.order.status = 'PREPARING'
                    obj.order.save()
                
                # Log approval
                from common.utils import create_audit_log, get_client_ip
                create_audit_log(
                    action='PAYMENT_PROOF_APPROVE',
                    user=request.user,
                    ip_address=get_client_ip(request),
                    description=f'Payment proof approved for order {obj.order.order_number}',
                    content_object=obj.order
                )
            else:
                obj.approved_by = None
                obj.approved_at = None
        
        super().save_model(request, obj, form, change)


@admin.register(PaymentInformation)
class PaymentInformationAdmin(admin.ModelAdmin):
    list_display = ['title', 'payment_method', 'is_active', 'sort_order']
    list_filter = ['payment_method', 'is_active']
    ordering = ['sort_order', 'title']
    
    fieldsets = (
        (None, {
            'fields': ('payment_method', 'title', 'description', 'is_active', 'sort_order')
        }),
        ('Account Details', {
            'fields': ('account_info', 'qr_code'),
        }),
    )


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(admin.ModelAdmin):
    list_display = ['order', 'old_status', 'new_status', 'changed_by', 'created_at']
    list_filter = ['old_status', 'new_status', 'created_at']
    search_fields = ['order__order_number']
    readonly_fields = ['order', 'old_status', 'new_status', 'changed_by', 'notes', 'created_at']
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False