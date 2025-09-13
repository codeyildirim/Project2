from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from common.models import City, IPBan
from catalog.models import Category, Product
from orders.models import Order

User = get_user_model()


class DashboardViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        
        # Create admin user
        self.admin_user = User.objects.create_user(
            nickname='admin',
            city=self.city,
            password='adminpass123',
            is_staff=True,
            is_superuser=True
        )
        
        # Create regular user
        self.regular_user = User.objects.create_user(
            nickname='user',
            city=self.city,
            password='userpass123'
        )
        
        self.category = Category.objects.create(name='Test Category')
        self.product = Product.objects.create(
            name='Test Product',
            short_description='Test description',
            long_description='Long test description',
            price=50.00,
            stock_quantity=10,
            category=self.category,
            is_active=True
        )
    
    def test_dashboard_requires_staff(self):
        """Test that dashboard views require staff permission"""
        # Try accessing with regular user
        self.client.force_login(self.regular_user)
        
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 302)  # Redirect to admin login
    
    def test_dashboard_home_view(self):
        """Test dashboard home view"""
        self.client.force_login(self.admin_user)
        
        response = self.client.get(reverse('dashboard:home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Dashboard')
    
    def test_users_list_view(self):
        """Test users list view"""
        self.client.force_login(self.admin_user)
        
        response = self.client.get(reverse('dashboard:users_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.regular_user.nickname)
    
    def test_user_detail_view(self):
        """Test user detail view"""
        self.client.force_login(self.admin_user)
        
        response = self.client.get(reverse('dashboard:user_detail', kwargs={'user_id': self.regular_user.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.regular_user.nickname)
    
    def test_orders_list_view(self):
        """Test orders list view"""
        self.client.force_login(self.admin_user)
        
        # Create test order
        order = Order.objects.create(
            user=self.regular_user,
            delivery_address={'test': 'address'},
            payment_method='IBAN',
            subtotal=50.00,
            total=50.00
        )
        
        response = self.client.get(reverse('dashboard:orders_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, order.order_number)
    
    def test_ip_ban_creation(self):
        """Test IP ban creation"""
        self.client.force_login(self.admin_user)
        
        response = self.client.post(reverse('dashboard:ip_ban_create'), {
            'ip_address': '192.168.1.100',
            'cidr_mask': 32,
            'ban_type': 'PERMANENT',
            'reason': 'Test ban'
        })
        
        # Should redirect on success
        self.assertEqual(response.status_code, 302)
        
        # Ban should be created
        ban = IPBan.objects.get(ip_address='192.168.1.100')
        self.assertEqual(ban.ban_type, 'PERMANENT')
        self.assertEqual(ban.created_by, self.admin_user)
    
    def test_product_quick_edit(self):
        """Test product quick edit"""
        self.client.force_login(self.admin_user)
        
        response = self.client.post(
            reverse('dashboard:product_quick_edit', kwargs={'product_id': self.product.id}),
            {
                'price': 75.00,
                'stock_quantity': 15,
                'is_active': True,
                'is_featured': True
            }
        )
        
        # Should redirect on success
        self.assertEqual(response.status_code, 302)
        
        # Product should be updated
        self.product.refresh_from_db()
        self.assertEqual(self.product.price, 75.00)
        self.assertEqual(self.product.stock_quantity, 15)
        self.assertTrue(self.product.is_featured)