from django.core.management.base import BaseCommand
from django.utils import timezone
from cart.models import Cart
from datetime import timedelta


class Command(BaseCommand):
    help = 'Clean up old inactive carts'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=30,
            help='Number of days to keep carts (default: 30)'
        )

    def handle(self, *args, **options):
        days = options['days']
        cutoff_date = timezone.now() - timedelta(days=days)
        
        # Find old carts
        old_carts = Cart.objects.filter(
            updated_at__lt=cutoff_date
        )
        
        count = old_carts.count()
        
        if count > 0:
            old_carts.delete()
            self.stdout.write(
                self.style.SUCCESS(f'Deleted {count} old carts older than {days} days')
            )
        else:
            self.stdout.write('No old carts found to delete')