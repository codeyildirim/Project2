from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from common.models import City
from catalog.models import Category, Product
from .models import ProductReview, ProductNote

User = get_user_model()


class ModerationModelTest(TestCase):
    def setUp(self):
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        self.user = User.objects.create_user(
            nickname='moderator',
            city=self.city,
            password='testpass123',
            is_staff=True
        )
        
        self.category = Category.objects.create(name='Test Category')
        self.product = Product.objects.create(
            name='Test Product',
            short_description='Test description',
            long_description='Long test description',
            price=50.00,
            stock_quantity=10,
            category=self.category
        )
    
    def test_product_review_creation(self):
        review = ProductReview.objects.create(
            product=self.product,
            title='Harika Ürün',
            content='Bu ürün gerçekten çok iyi.',
            rating=5,
            pros='Kaliteli\nDoğal',
            cons='Biraz pahalı',
            usage_tips='Günde 2 kez kullanın',
            author=self.user,
            is_published=True
        )
        
        self.assertEqual(review.product, self.product)
        self.assertEqual(review.rating, 5)
        self.assertTrue(review.is_published)
        
        # Test list methods
        pros_list = review.get_pros_list()
        self.assertEqual(len(pros_list), 2)
        self.assertIn('Kaliteli', pros_list)
        self.assertIn('Doğal', pros_list)
    
    def test_product_note_creation(self):
        note = ProductNote.objects.create(
            product=self.product,
            title='Stok Kontrolü',
            content='Stok seviyesini kontrol et',
            note_type='TODO',
            priority=3,
            author=self.user
        )
        
        self.assertEqual(note.product, self.product)
        self.assertEqual(note.note_type, 'TODO')
        self.assertEqual(note.priority, 3)
        self.assertFalse(note.is_resolved)
    
    def test_note_resolution(self):
        note = ProductNote.objects.create(
            product=self.product,
            title='Test Note',
            content='Test content',
            author=self.user
        )
        
        # Mark as resolved
        note.mark_resolved(self.user)
        
        self.assertTrue(note.is_resolved)
        self.assertEqual(note.resolved_by, self.user)
        self.assertIsNotNone(note.resolved_at)


class ModerationViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.city = City.objects.create(name='İstanbul', plate_code=34)
        
        # Create staff user
        self.staff_user = User.objects.create_user(
            nickname='moderator',
            city=self.city,
            password='testpass123',
            is_staff=True
        )
        
        # Create regular user
        self.regular_user = User.objects.create_user(
            nickname='regularuser',
            city=self.city,
            password='testpass123'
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
    
    def test_moderation_views_require_staff(self):
        """Test that moderation views require staff permission"""
        # Try accessing with regular user
        self.client.force_login(self.regular_user)
        
        response = self.client.get(reverse('moderation:product_list'))
        self.assertEqual(response.status_code, 302)  # Redirect to admin login
        
        response = self.client.get(reverse('moderation:product_detail', kwargs={'product_id': self.product.id}))
        self.assertEqual(response.status_code, 302)
    
    def test_product_moderation_list_view(self):
        """Test product moderation list view"""
        self.client.force_login(self.staff_user)
        
        response = self.client.get(reverse('moderation:product_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)
    
    def test_product_moderation_detail_view(self):
        """Test product moderation detail view"""
        self.client.force_login(self.staff_user)
        
        response = self.client.get(reverse('moderation:product_detail', kwargs={'product_id': self.product.id}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.product.name)
    
    def test_product_review_creation(self):
        """Test product review creation"""
        self.client.force_login(self.staff_user)
        
        response = self.client.post(reverse('moderation:product_review_create', kwargs={'product_id': self.product.id}), {
            'title': 'Test Review',
            'content': 'This is a test review',
            'rating': 4,
            'pros': 'Good quality',
            'cons': 'A bit expensive',
            'usage_tips': 'Use twice daily',
            'is_published': True
        })
        
        # Should redirect on success
        self.assertEqual(response.status_code, 302)
        
        # Review should be created
        review = ProductReview.objects.get(product=self.product)
        self.assertEqual(review.title, 'Test Review')
        self.assertEqual(review.rating, 4)
        self.assertTrue(review.is_published)
        self.assertEqual(review.author, self.staff_user)
    
    def test_product_note_creation(self):
        """Test product note creation"""
        self.client.force_login(self.staff_user)
        
        response = self.client.post(reverse('moderation:product_note_create', kwargs={'product_id': self.product.id}), {
            'title': 'Stock Check',
            'content': 'Need to check stock levels',
            'note_type': 'TODO',
            'priority': 3
        })
        
        # Should redirect on success
        self.assertEqual(response.status_code, 302)
        
        # Note should be created
        note = ProductNote.objects.get(product=self.product)
        self.assertEqual(note.title, 'Stock Check')
        self.assertEqual(note.note_type, 'TODO')
        self.assertEqual(note.priority, 3)
        self.assertEqual(note.author, self.staff_user)
        self.assertFalse(note.is_resolved)
    
    def test_note_resolution(self):
        """Test note resolution"""
        self.client.force_login(self.staff_user)
        
        # Create note
        note = ProductNote.objects.create(
            product=self.product,
            title='Test Note',
            content='Test content',
            author=self.staff_user
        )
        
        # Mark as resolved
        response = self.client.post(reverse('moderation:product_note_resolve', kwargs={'note_id': note.id}))
        self.assertEqual(response.status_code, 302)
        
        # Note should be resolved
        note.refresh_from_db()
        self.assertTrue(note.is_resolved)
        self.assertEqual(note.resolved_by, self.staff_user)
        self.assertIsNotNone(note.resolved_at)
    
    def test_notes_dashboard(self):
        """Test notes dashboard"""
        self.client.force_login(self.staff_user)
        
        # Create some notes
        ProductNote.objects.create(
            product=self.product,
            title='Unresolved Note',
            content='This is unresolved',
            author=self.staff_user,
            priority=5
        )
        
        resolved_note = ProductNote.objects.create(
            product=self.product,
            title='Resolved Note',
            content='This is resolved',
            author=self.staff_user,
            priority=2
        )
        resolved_note.mark_resolved(self.staff_user)
        
        response = self.client.get(reverse('moderation:notes_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Unresolved Note')
        self.assertNotContains(response, 'Resolved Note')  # Resolved notes shouldn't appear in unresolved list
    
    def test_reviews_dashboard(self):
        """Test reviews dashboard"""
        self.client.force_login(self.staff_user)
        
        # Create review
        ProductReview.objects.create(
            product=self.product,
            title='Test Review',
            content='Test content',
            rating=4,
            author=self.staff_user,
            is_published=True
        )
        
        response = self.client.get(reverse('moderation:reviews_dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Review')