from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from common.utils import create_audit_log
from .models import Order, OrderStatusHistory, PaymentProof


@receiver(pre_save, sender=Order)
def track_order_status_change(sender, instance, **kwargs):
    """Track order status changes"""
    if instance.pk:  # Existing order
        try:
            old_instance = Order.objects.get(pk=instance.pk)
            if old_instance.status != instance.status:
                # Status changed, create history record
                OrderStatusHistory.objects.create(
                    order=instance,
                    old_status=old_instance.status,
                    new_status=instance.status,
                    notes=f'Status changed from {old_instance.get_status_display()} to {instance.get_status_display()}'
                )
        except Order.DoesNotExist:
            pass


@receiver(post_save, sender=PaymentProof)
def payment_proof_uploaded(sender, instance, created, **kwargs):
    """Handle payment proof upload"""
    if created:
        # Auto-update order status to under review
        if instance.order.status == 'PENDING_PAYMENT':
            instance.order.status = 'UNDER_REVIEW'
            instance.order.save()