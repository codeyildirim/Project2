from django.urls import path
from . import views

app_name = 'orders'

urlpatterns = [
    # Checkout
    path('checkout/', views.checkout_view, name='checkout'),
    
    # Orders
    path('', views.order_list_view, name='order_list'),
    path('<uuid:order_id>/', views.order_detail_view, name='order_detail'),
    path('<uuid:order_id>/cancel/', views.cancel_order_view, name='cancel_order'),
    path('<uuid:order_id>/upload-proof/', views.upload_payment_proof_view, name='upload_payment_proof'),
    
    # Addresses
    path('addresses/', views.address_list_view, name='address_list'),
    path('addresses/add/', views.address_create_view, name='address_create'),
    path('addresses/<int:address_id>/edit/', views.address_edit_view, name='address_edit'),
    path('addresses/<int:address_id>/delete/', views.address_delete_view, name='address_delete'),
    path('addresses/<int:address_id>/set-default/', views.set_default_address_view, name='set_default_address'),
]