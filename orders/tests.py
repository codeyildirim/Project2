from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from decimal import Decimal
from common.models import City
from catalog.models import Category, Product
from cart.models import Cart, CartItem
from .models import Address, Order, OrderItem, PaymentProof, PaymentInformation

User = get_user_model()


class AddressModelTest(TestCase):
    def setUp(self):
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        self.user = User.objects.create_user(
            nickname='testuser',
            city=self.city,
            password='testpass123'
        )
    
    def test_address_creation(self):
        address = Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Mahallesi, Test Sokak No:1',
            is_default=True
        )
        
        self.assertEqual(address.user, self.user)
        self.assertEqual(address.get_full_name(), 'Test User')
        self.assertTrue(address.is_default)
    
    def test_default_address_uniqueness(self):
        # Create first default address
        address1 = Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Mahallesi, Test Sokak No:1',
            is_default=True
        )
        
        # Create second default address
        address2 = Address.objects.create(
            user=self.user,
            title='İş',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Beşiktaş',
            address_line='İş Mahallesi, İş Sokak No:1',
            is_default=True
        )
        
        # First address should no longer be default
        address1.refresh_from_db()
        self.assertFalse(address1.is_default)
        self.assertTrue(address2.is_default)


class OrderModelTest(TestCase):
    def setUp(self):
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        self.user = User.objects.create_user(
            nickname='testuser',
            city=self.city,
            password='testpass123'
        )
        
        self.category = Category.objects.create(name='Test Category')
        self.product = Product.objects.create(
            name='Test Product',
            short_description='Test description',
            long_description='Long test description',
            price=Decimal('50.00'),
            stock_quantity=10,
            category=self.category
        )
    
    def test_order_creation(self):
        order = Order.objects.create(
            user=self.user,
            delivery_address={
                'first_name': 'Test',
                'last_name': 'User',
                'phone': '0555 123 4567',
                'city': 'İstanbul',
                'district': 'Kadıköy',
                'address_line': 'Test Address'
            },
            payment_method='IBAN',
            subtotal=Decimal('50.00'),
            total=Decimal('50.00')
        )
        
        self.assertTrue(order.order_number)  # Auto-generated
        self.assertEqual(order.status, 'PENDING_PAYMENT')
        self.assertEqual(order.user, self.user)
    
    def test_order_item_creation(self):
        order = Order.objects.create(
            user=self.user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=Decimal('100.00'),
            total=Decimal('100.00')
        )
        
        order_item = OrderItem.objects.create(
            order=order,
            product_id=self.product.id,
            product_name=self.product.name,
            product_sku=self.product.sku,
            unit_price=self.product.price,
            quantity=2,
            total_price=self.product.price * 2,
            product_data={'name': self.product.name}
        )
        
        self.assertEqual(order_item.quantity, 2)
        self.assertEqual(order_item.total_price, Decimal('100.00'))
    
    def test_order_status_methods(self):
        order = Order.objects.create(
            user=self.user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=Decimal('50.00'),
            total=Decimal('50.00'),
            status='PENDING_PAYMENT'
        )
        
        # Can cancel when pending payment
        self.assertTrue(order.can_cancel())
        self.assertTrue(order.can_upload_payment_proof())
        
        # Cannot cancel when shipped
        order.status = 'SHIPPED'
        order.save()
        self.assertFalse(order.can_cancel())
        self.assertFalse(order.can_upload_payment_proof())


class OrderViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        self.user = User.objects.create_user(
            nickname='testuser',
            city=self.city,
            password='testpass123'
        )
        
        self.category = Category.objects.create(name='Test Category')
        self.product = Product.objects.create(
            name='Test Product',
            short_description='Test description',
            long_description='Long test description',
            price=Decimal('50.00'),
            stock_quantity=10,
            category=self.category,
            is_active=True
        )
        
        # Create payment method
        self.payment_info = PaymentInformation.objects.create(
            payment_method='IBAN',
            title='Banka Havalesi',
            description='IBAN ile ödeme',
            account_info={'iban': 'TR123456789'},
            is_active=True
        )
        
        # Create address
        self.address = Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Address',
            is_default=True
        )
    
    def test_checkout_view_requires_login(self):
        response = self.client.get(reverse('orders:checkout'))
        self.assertEqual(response.status_code, 302)  # Redirect to login
    
    def test_checkout_view_empty_cart(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('orders:checkout'))
        self.assertEqual(response.status_code, 302)  # Redirect to cart
    
    def test_checkout_view_with_cart(self):
        self.client.force_login(self.user)
        
        # Create cart with items
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=1)
        
        response = self.client.get(reverse('orders:checkout'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Sipariş Ver')
    
    def test_checkout_post_valid(self):
        self.client.force_login(self.user)
        
        # Create cart with items
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=1)
        
        response = self.client.post(reverse('orders:checkout'), {
            'address': self.address.id,
            'payment_method': 'IBAN',
            'notes': 'Test notes'
        })
        
        # Should redirect to order detail
        self.assertEqual(response.status_code, 302)
        
        # Order should be created
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.status, 'PENDING_PAYMENT')
        self.assertEqual(order.items.count(), 1)
        
        # Cart should be cleared
        cart.refresh_from_db()
        self.assertEqual(cart.items.count(), 0)
    
    def test_order_list_view(self):
        self.client.force_login(self.user)
        
        # Create order
        order = Order.objects.create(
            user=self.user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=Decimal('50.00'),
            total=Decimal('50.00')
        )
        
        response = self.client.get(reverse('orders:order_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_number)
    
    def test_order_detail_view(self):
        self.client.force_login(self.user)
        
        # Create order
        order = Order.objects.create(
            user=self.user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=Decimal('50.00'),
            total=Decimal('50.00')
        )
        
        response = self.client.get(reverse('orders:order_detail', kwargs={'order_id': order.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_number)
    
    def test_payment_proof_upload(self):
        self.client.force_login(self.user)
        
        # Create order
        order = Order.objects.create(
            user=self.user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=Decimal('50.00'),
            total=Decimal('50.00'),
            status='PENDING_PAYMENT'
        )
        
        # Create test image file
        test_file = SimpleUploadedFile(
            "test.jpg",
            b"file_content",
            content_type="image/jpeg"
        )
        
        response = self.client.post(
            reverse('orders:upload_payment_proof', kwargs={'order_id': order.id}),
            {'file': test_file}
        )
        
        # Should redirect to order detail
        self.assertEqual(response.status_code, 302)
        
        # Payment proof should be created
        self.assertTrue(PaymentProof.objects.filter(order=order).exists())
        
        # Order status should be updated
        order.refresh_from_db()
        self.assertEqual(order.status, 'UNDER_REVIEW')


class AddressViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        self.user = User.objects.create_user(
            nickname='testuser',
            city=self.city,
            password='testpass123'
        )
    
    def test_address_list_view(self):
        self.client.force_login(self.user)
        
        # Create address
        Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Address'
        )
        
        response = self.client.get(reverse('orders:address_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test User')
    
    def test_address_create_view(self):
        self.client.force_login(self.user)
        
        response = self.client.post(reverse('orders:address_create'), {
            'title': 'Ev',
            'first_name': 'Test',
            'last_name': 'User',
            'phone': '0555 123 4567',
            'city': self.city.id,
            'district': 'Kadıköy',
            'address_line': 'Test Address',
            'is_default': True
        })
        
        # Should redirect to address list
        self.assertEqual(response.status_code, 302)
        
        # Address should be created
        address = Address.objects.get(user=self.user)
        self.assertEqual(address.title, 'Ev')
        self.assertTrue(address.is_default)
    
    def test_address_edit_view(self):
        self.client.force_login(self.user)
        
        # Create address
        address = Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Address'
        )
        
        response = self.client.post(
            reverse('orders:address_edit', kwargs={'address_id': address.id}),
            {
                'title': 'İş',
                'first_name': 'Test',
                'last_name': 'User',
                'phone': '0555 123 4567',
                'city': self.city.id,
                'district': 'Beşiktaş',
                'address_line': 'Updated Address',
                'is_default': False
            }
        )
        
        # Should redirect to address list
        self.assertEqual(response.status_code, 302)
        
        # Address should be updated
        address.refresh_from_db()
        self.assertEqual(address.title, 'İş')
        self.assertEqual(address.district, 'Beşiktaş')
    
    def test_address_delete_view(self):
        self.client.force_login(self.user)
        
        # Create address
        address = Address.objects.create(
            user=self.user,
            title='Ev',
            first_name='Test',
            last_name='User',
            phone='0555 123 4567',
            city=self.city,
            district='Kadıköy',
            address_line='Test Address'
        )
        
        response = self.client.post(
            reverse('orders:address_delete', kwargs={'address_id': address.id})
        )
        
        # Should redirect to address list
        self.assertEqual(response.status_code, 302)
        
        # Address should be deleted
        self.assertFalse(Address.objects.filter(id=address.id).exists())