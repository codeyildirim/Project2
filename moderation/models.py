from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from catalog.models import Product
import uuid

User = get_user_model()


class ProductReview(models.Model):
    """Admin reviews for products"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name='admin_review'
    )
    
    # Review content
    title = models.CharField(max_length=200)
    content = models.TextField(help_text='Markdown desteklenir')
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='1-5 yıldız arası'
    )
    
    # Review details
    pros = models.TextField(blank=True, help_text='Artıları (her satıra bir madde)')
    cons = models.TextField(blank=True, help_text='Eksileri (her satıra bir madde)')
    usage_tips = models.TextField(blank=True, help_text='Kullanım önerileri')
    
    # Publishing
    is_published = models.BooleanField(default=False)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['product']),
            models.Index(fields=['is_published']),
            models.Index(fields=['rating']),
        ]
    
    def __str__(self):
        return f"Review: {self.product.name}"
    
    def get_pros_list(self):
        """Get pros as list"""
        if not self.pros:
            return []
        return [pro.strip() for pro in self.pros.split('\n') if pro.strip()]
    
    def get_cons_list(self):
        """Get cons as list"""
        if not self.cons:
            return []
        return [con.strip() for con in self.cons.split('\n') if con.strip()]
    
    def get_usage_tips_list(self):
        """Get usage tips as list"""
        if not self.usage_tips:
            return []
        return [tip.strip() for tip in self.usage_tips.split('\n') if tip.strip()]
    
    def get_star_range(self):
        """Get range for star display"""
        return range(1, 6)
    
    def get_filled_stars(self):
        """Get range of filled stars"""
        return range(1, self.rating + 1)
    
    def get_empty_stars(self):
        """Get range of empty stars"""
        return range(self.rating + 1, 6)


class ProductNote(models.Model):
    """Internal notes for products (admin only)"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='admin_notes'
    )
    
    title = models.CharField(max_length=200)
    content = models.TextField()
    
    # Note type
    NOTE_TYPES = [
        ('INFO', 'Bilgi'),
        ('WARNING', 'Uyarı'),
        ('TODO', 'Yapılacak'),
        ('SUPPLIER', 'Tedarikçi Notu'),
        ('QUALITY', 'Kalite Notu'),
        ('MARKETING', 'Pazarlama Notu'),
    ]
    
    note_type = models.CharField(max_length=20, choices=NOTE_TYPES, default='INFO')
    priority = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='1=Düşük, 5=Yüksek'
    )
    
    # Status
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_notes'
    )
    
    # Author
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-priority', '-created_at']
        indexes = [
            models.Index(fields=['product']),
            models.Index(fields=['note_type']),
            models.Index(fields=['is_resolved']),
            models.Index(fields=['priority']),
        ]
    
    def __str__(self):
        return f"{self.get_note_type_display()}: {self.title}"
    
    def get_priority_display_class(self):
        """Get CSS class for priority"""
        priority_classes = {
            1: 'secondary',
            2: 'info',
            3: 'warning',
            4: 'danger',
            5: 'danger'
        }
        return priority_classes.get(self.priority, 'secondary')
    
    def get_type_display_class(self):
        """Get CSS class for note type"""
        type_classes = {
            'INFO': 'info',
            'WARNING': 'warning',
            'TODO': 'primary',
            'SUPPLIER': 'success',
            'QUALITY': 'danger',
            'MARKETING': 'purple'
        }
        return type_classes.get(self.note_type, 'secondary')
    
    def mark_resolved(self, user):
        """Mark note as resolved"""
        from django.utils import timezone
        self.is_resolved = True
        self.resolved_at = timezone.now()
        self.resolved_by = user
        self.save()


class ProductImage(models.Model):
    """Additional product images with moderation"""
    
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='moderation_images'
    )
    
    image = models.ImageField(upload_to='moderation/images/')
    title = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    
    # Moderation
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_images'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    
    # Upload info
    uploaded_by = models.ForeignKey(User, on_delete=models.PROTECT)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-uploaded_at']
        indexes = [
            models.Index(fields=['product']),
            models.Index(fields=['is_approved']),
        ]
    
    def __str__(self):
        return f"Image for {self.product.name}"