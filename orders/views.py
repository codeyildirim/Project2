from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.urls import reverse
from django.utils import timezone
from django.db import transaction
from cart.models import Cart
from catalog.models import Product
from common.utils import get_client_ip, create_audit_log, calculate_shipping_cost
from .models import Address, Order, OrderItem, PaymentProof, PaymentInformation
from .forms import AddressForm, CheckoutForm, PaymentProofForm


@login_required
def checkout_view(request):
    """Checkout process"""
    try:
        cart = Cart.objects.get(user=request.user)
        if not cart.items.exists():
            messages.error(request, 'Sepetiniz boş')
            return redirect('cart:cart')
    except Cart.DoesNotExist:
        messages.error(request, 'Sepetiniz bulunamadı')
        return redirect('cart:cart')
    
    if request.method == 'POST':
        form = CheckoutForm(request.user, request.POST)
        if form.is_valid():
            with transaction.atomic():
                # Create order
                order = create_order_from_cart(request.user, cart, form.cleaned_data)
                
                # Clear cart
                cart.clear()
                
                # Log order creation
                create_audit_log(
                    action='ORDER_CREATE',
                    user=request.user,
                    ip_address=get_client_ip(request),
                    description=f'Order {order.order_number} created',
                    content_object=order
                )
                
                messages.success(request, f'Siparişiniz oluşturuldu: {order.order_number}')
                return redirect('orders:order_detail', order_id=order.id)
    else:
        form = CheckoutForm(request.user)
    
    # Get payment methods
    payment_methods = PaymentInformation.objects.filter(is_active=True)
    
    context = {
        'form': form,
        'cart': cart,
        'cart_items': cart.items.select_related('product').all(),
        'payment_methods': payment_methods,
        'shipping_cost': calculate_shipping_cost(cart.user.city.name, cart.get_total_weight()),
    }
    
    return render(request, 'orders/checkout.html', context)


def create_order_from_cart(user, cart, form_data):
    """Create order from cart"""
    # Calculate totals
    subtotal = cart.get_subtotal()
    coupon_discount = cart.get_coupon_discount()
    shipping_cost = calculate_shipping_cost(user.city.name, cart.get_total_weight())
    total = subtotal - coupon_discount + shipping_cost
    
    # Create order
    order = Order.objects.create(
        user=user,
        delivery_address=form_data['address_snapshot'],
        payment_method=form_data['payment_method'],
        subtotal=subtotal,
        coupon_discount=coupon_discount,
        shipping_cost=shipping_cost,
        total=total,
        coupon=cart.coupon,
        coupon_code=cart.coupon.code if cart.coupon else '',
        customer_notes=form_data.get('notes', '')
    )
    
    # Create order items
    for cart_item in cart.items.all():
        OrderItem.objects.create(
            order=order,
            product_id=cart_item.product.id,
            product_name=cart_item.product.name,
            product_sku=cart_item.product.sku,
            unit_price=cart_item.product.price,
            quantity=cart_item.quantity,
            total_price=cart_item.get_total(),
            product_data={
                'name': cart_item.product.name,
                'description': cart_item.product.short_description,
                'category': cart_item.product.category.name,
                'unit': cart_item.product.unit,
            }
        )
    
    return order


@login_required
def order_list_view(request):
    """User's order list"""
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    
    context = {
        'orders': orders,
    }
    
    return render(request, 'orders/order_list.html', context)


@login_required
def order_detail_view(request, order_id):
    """Order detail view"""
    order = get_object_or_404(
        Order.objects.prefetch_related('items', 'status_history'),
        id=order_id,
        user=request.user
    )
    
    context = {
        'order': order,
        'can_upload_proof': order.can_upload_payment_proof(),
        'payment_info': None
    }
    
    # Get payment information if payment is pending
    if order.status == 'PENDING_PAYMENT':
        try:
            context['payment_info'] = PaymentInformation.objects.get(
                payment_method=order.payment_method,
                is_active=True
            )
        except PaymentInformation.DoesNotExist:
            pass
    
    return render(request, 'orders/order_detail.html', context)


@login_required
def upload_payment_proof_view(request, order_id):
    """Upload payment proof"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    if not order.can_upload_payment_proof():
        messages.error(request, 'Bu sipariş için ödeme kanıtı yükleyemezsiniz')
        return redirect('orders:order_detail', order_id=order.id)
    
    if request.method == 'POST':
        form = PaymentProofForm(request.POST, request.FILES)
        if form.is_valid():
            # Delete existing proof if any
            if hasattr(order, 'payment_proof'):
                order.payment_proof.delete()
            
            # Create new proof
            proof = form.save(commit=False)
            proof.order = order
            proof.save()
            
            # Update order status
            order.status = 'UNDER_REVIEW'
            order.save()
            
            # Log the upload
            create_audit_log(
                action='PAYMENT_PROOF_UPLOAD',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'Payment proof uploaded for order {order.order_number}',
                content_object=order
            )
            
            messages.success(request, 'Ödeme kanıtınız yüklendi ve incelemeye alındı')
            return redirect('orders:order_detail', order_id=order.id)
    else:
        form = PaymentProofForm()
    
    # Get payment information
    try:
        payment_info = PaymentInformation.objects.get(
            payment_method=order.payment_method,
            is_active=True
        )
    except PaymentInformation.DoesNotExist:
        payment_info = None
    
    context = {
        'form': form,
        'order': order,
        'payment_info': payment_info,
    }
    
    return render(request, 'orders/upload_payment_proof.html', context)


@login_required
def cancel_order_view(request, order_id):
    """Cancel order"""
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    if not order.can_cancel():
        messages.error(request, 'Bu sipariş iptal edilemez')
        return redirect('orders:order_detail', order_id=order.id)
    
    if request.method == 'POST':
        order.status = 'CANCELLED'
        order.save()
        
        # Log cancellation
        create_audit_log(
            action='ORDER_CANCEL',
            user=request.user,
            ip_address=get_client_ip(request),
            description=f'Order {order.order_number} cancelled by user',
            content_object=order
        )
        
        messages.success(request, 'Siparişiniz iptal edildi')
        return redirect('orders:order_list')
    
    return render(request, 'orders/cancel_order.html', {'order': order})


@login_required
def address_list_view(request):
    """User's address list"""
    addresses = Address.objects.filter(user=request.user)
    
    context = {
        'addresses': addresses,
    }
    
    return render(request, 'orders/address_list.html', context)


@login_required
def address_create_view(request):
    """Create new address"""
    if request.method == 'POST':
        form = AddressForm(request.POST)
        if form.is_valid():
            address = form.save(commit=False)
            address.user = request.user
            address.save()
            
            messages.success(request, 'Adres eklendi')
            return redirect('orders:address_list')
    else:
        form = AddressForm()
    
    context = {
        'form': form,
        'title': 'Yeni Adres Ekle'
    }
    
    return render(request, 'orders/address_form.html', context)


@login_required
def address_edit_view(request, address_id):
    """Edit address"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    if request.method == 'POST':
        form = AddressForm(request.POST, instance=address)
        if form.is_valid():
            form.save()
            messages.success(request, 'Adres güncellendi')
            return redirect('orders:address_list')
    else:
        form = AddressForm(instance=address)
    
    context = {
        'form': form,
        'address': address,
        'title': 'Adres Düzenle'
    }
    
    return render(request, 'orders/address_form.html', context)


@login_required
@require_http_methods(["POST"])
def address_delete_view(request, address_id):
    """Delete address"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    address.delete()
    messages.success(request, 'Adres silindi')
    
    return redirect('orders:address_list')


@login_required
@require_http_methods(["POST"])
def set_default_address_view(request, address_id):
    """Set default address"""
    address = get_object_or_404(Address, id=address_id, user=request.user)
    
    # Remove default from all user addresses
    Address.objects.filter(user=request.user).update(is_default=False)
    
    # Set this address as default
    address.is_default = True
    address.save()
    
    return JsonResponse({'success': True, 'message': 'Varsayılan adres güncellendi'})