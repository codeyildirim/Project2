from django.urls import path
from . import views

app_name = 'moderation'

urlpatterns = [
    # Product moderation
    path('products/', views.product_moderation_list, name='product_list'),
    path('products/<uuid:product_id>/', views.product_moderation_detail, name='product_detail'),
    
    # Product reviews
    path('products/<uuid:product_id>/review/', views.product_review_create, name='product_review_create'),
    path('products/<uuid:product_id>/review/delete/', views.product_review_delete, name='product_review_delete'),
    
    # Product notes
    path('products/<uuid:product_id>/note/', views.product_note_create, name='product_note_create'),
    path('notes/<uuid:note_id>/edit/', views.product_note_edit, name='product_note_edit'),
    path('notes/<uuid:note_id>/resolve/', views.product_note_resolve, name='product_note_resolve'),
    path('notes/<uuid:note_id>/delete/', views.product_note_delete, name='product_note_delete'),
    
    # Dashboards
    path('notes/', views.notes_dashboard, name='notes_dashboard'),
    path('reviews/', views.reviews_dashboard, name='reviews_dashboard'),
]