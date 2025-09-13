from django.contrib import admin
from django.utils.html import format_html
from .models import ProductReview, ProductNote, ProductImage


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ['product', 'title', 'rating', 'is_published', 'author', 'created_at']
    list_filter = ['rating', 'is_published', 'created_at', 'author']
    search_fields = ['product__name', 'title', 'content']
    readonly_fields = ['author', 'created_at', 'updated_at']
    
    fieldsets = (
        (None, {
            'fields': ('product', 'title', 'content', 'rating')
        }),
        ('Details', {
            'fields': ('pros', 'cons', 'usage_tips')
        }),
        ('Publishing', {
            'fields': ('is_published', 'author')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.author = request.user
        super().save_model(request, obj, form, change)


@admin.register(ProductNote)
class ProductNoteAdmin(admin.ModelAdmin):
    list_display = [
        'product', 'title', 'note_type', 'priority_badge', 
        'is_resolved', 'author', 'created_at'
    ]
    list_filter = ['note_type', 'priority', 'is_resolved', 'created_at', 'author']
    search_fields = ['product__name', 'title', 'content']
    readonly_fields = ['author', 'resolved_by', 'resolved_at', 'created_at', 'updated_at']
    
    fieldsets = (
        (None, {
            'fields': ('product', 'title', 'content', 'note_type', 'priority')
        }),
        ('Status', {
            'fields': ('is_resolved', 'resolved_by', 'resolved_at')
        }),
        ('Author', {
            'fields': ('author',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def priority_badge(self, obj):
        class_name = obj.get_priority_display_class()
        return format_html(
            '<span class="badge bg-{}">{}</span>',
            class_name,
            obj.priority
        )
    priority_badge.short_description = 'Priority'
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.author = request.user
        
        # Auto-resolve if marked as resolved
        if change and obj.is_resolved and not obj.resolved_by:
            obj.mark_resolved(request.user)
        
        super().save_model(request, obj, form, change)


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ['product', 'title', 'is_approved', 'uploaded_by', 'uploaded_at']
    list_filter = ['is_approved', 'uploaded_at']
    search_fields = ['product__name', 'title']
    readonly_fields = ['uploaded_by', 'uploaded_at', 'approved_by', 'approved_at']
    
    def save_model(self, request, obj, form, change):
        if not change:
            obj.uploaded_by = request.user
        
        # Auto-set approval info
        if change and obj.is_approved and not obj.approved_by:
            from django.utils import timezone
            obj.approved_by = request.user
            obj.approved_at = timezone.now()
        
        super().save_model(request, obj, form, change)