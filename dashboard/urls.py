from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    # Main dashboard
    path('', views.dashboard_home, name='home'),
    
    # Users management
    path('users/', views.users_list, name='users_list'),
    path('users/<uuid:user_id>/', views.user_detail, name='user_detail'),
    path('users/<uuid:user_id>/edit/', views.user_edit, name='user_edit'),
    
    # Orders management
    path('orders/', views.orders_list, name='orders_list'),
    path('orders/<uuid:order_id>/', views.order_detail, name='order_detail'),
    path('orders/<uuid:order_id>/update-status/', views.update_order_status, name='update_order_status'),
    
    # Payment proofs
    path('payment-proofs/', views.payment_proofs_list, name='payment_proofs_list'),
    path('payment-proofs/<int:proof_id>/approve/', views.approve_payment_proof, name='approve_payment_proof'),
    
    # Products management
    path('products/', views.products_list, name='products_list'),
    path('products/<uuid:product_id>/quick-edit/', views.product_quick_edit, name='product_quick_edit'),
    
    # IP bans
    path('ip-bans/', views.ip_bans_list, name='ip_bans_list'),
    path('ip-bans/create/', views.ip_ban_create, name='ip_ban_create'),
    path('ip-bans/<uuid:ban_id>/toggle/', views.ip_ban_toggle, name='ip_ban_toggle'),
    
    # Coupons
    path('coupons/', views.coupons_list, name='coupons_list'),
    
    # System
    path('audit-logs/', views.audit_logs, name='audit_logs'),
    path('analytics/', views.analytics, name='analytics'),
]