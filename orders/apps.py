from django.apps import AppConfig


class OrdersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'orders'
    verbose_name = 'Orders'

    def ready(self):
        # Signals'ı burada import et
        try:
            from . import signals
        except ImportError:
            pass  # Eğer signals dosyası yoksa veya hata varsa devam et