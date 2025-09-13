from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Count, Sum, Q, Avg
from django.utils import timezone
from django.core.paginator import Paginator
from datetime import timedelta, datetime
from accounts.models import User
from catalog.models import Product, Category, Coupon
from orders.models import Order, PaymentProof
from common.models import AuditLog, IPBan, City
from moderation.models import ProductNote, ProductReview
from .forms import IPBanForm, UserEditForm, ProductQuickEditForm


@staff_member_required
def dashboard_home(request):
    """Main dashboard view"""
    # Date ranges for stats
    today = timezone.now().date()
    last_30_days = today - timedelta(days=30)
    last_7_days = today - timedelta(days=7)
    
    # Basic stats
    stats = {
        'total_users': User.objects.count(),
        'new_users_30d': User.objects.filter(created_at__date__gte=last_30_days).count(),
        'total_products': Product.objects.count(),
        'active_products': Product.objects.filter(is_active=True).count(),
        'total_orders': Order.objects.count(),
        'pending_orders': Order.objects.filter(status='PENDING_PAYMENT').count(),
        'total_revenue': Order.objects.filter(status='COMPLETED').aggregate(
            total=Sum('total')
        )['total'] or 0,
        'revenue_30d': Order.objects.filter(
            status='COMPLETED',
            created_at__date__gte=last_30_days
        ).aggregate(total=Sum('total'))['total'] or 0,
    }
    
    # Recent activity
    recent_orders = Order.objects.select_related('user').order_by('-created_at')[:10]
    recent_users = User.objects.order_by('-created_at')[:10]
    pending_payment_proofs = PaymentProof.objects.filter(
        is_approved=False
    ).select_related('order__user').order_by('-uploaded_at')[:10]
    
    # Unresolved notes
    unresolved_notes = ProductNote.objects.filter(
        is_resolved=False,
        priority__gte=4
    ).select_related('product', 'author').order_by('-priority', '-created_at')[:5]
    
    # Low stock products
    low_stock_products = Product.objects.filter(
        is_active=True,
        stock_quantity__lte=5
    ).order_by('stock_quantity')[:10]
    
    # Popular products (by order count)
    popular_products = Product.objects.filter(
        is_active=True
    ).annotate(
        order_count=Count('orderitem')
    ).order_by('-order_count')[:10]
    
    context = {
        'stats': stats,
        'recent_orders': recent_orders,
        'recent_users': recent_users,
        'pending_payment_proofs': pending_payment_proofs,
        'unresolved_notes': unresolved_notes,
        'low_stock_products': low_stock_products,
        'popular_products': popular_products,
    }
    
    return render(request, 'dashboard/home.html', context)


@staff_member_required
def users_list(request):
    """Users management"""
    users = User.objects.select_related('city').annotate(
        order_count=Count('orders'),
        total_spent=Sum('orders__total', filter=Q(orders__status='COMPLETED'))
    ).order_by('-created_at')
    
    # Filters
    search_query = request.GET.get('q')
    if search_query:
        users = users.filter(
            Q(nickname__icontains=search_query) |
            Q(city__name__icontains=search_query)
        )
    
    is_banned = request.GET.get('banned')
    if is_banned == 'yes':
        users = users.filter(is_banned=True)
    elif is_banned == 'no':
        users = users.filter(is_banned=False)
    
    # Pagination
    paginator = Paginator(users, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'users': page_obj,
        'search_query': search_query,
        'is_banned': is_banned,
    }
    
    return render(request, 'dashboard/users_list.html', context)


@staff_member_required
def user_detail(request, user_id):
    """User detail view"""
    user = get_object_or_404(
        User.objects.select_related('city').prefetch_related('orders', 'addresses'),
        id=user_id
    )
    
    # User stats
    user_stats = {
        'total_orders': user.orders.count(),
        'completed_orders': user.orders.filter(status='COMPLETED').count(),
        'total_spent': user.orders.filter(status='COMPLETED').aggregate(
            total=Sum('total')
        )['total'] or 0,
        'avg_order_value': user.orders.filter(status='COMPLETED').aggregate(
            avg=Avg('total')
        )['avg'] or 0,
    }
    
    # Recent orders
    recent_orders = user.orders.order_by('-created_at')[:10]
    
    # Recent audit logs
    recent_logs = AuditLog.objects.filter(user=user).order_by('-timestamp')[:20]
    
    context = {
        'user': user,
        'user_stats': user_stats,
        'recent_orders': recent_orders,
        'recent_logs': recent_logs,
    }
    
    return render(request, 'dashboard/user_detail.html', context)


@staff_member_required
def user_edit(request, user_id):
    """Edit user"""
    user = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            
            # Log the action
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='USER_EDIT',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'User {user.nickname} edited by admin',
                content_object=user
            )
            
            messages.success(request, 'Kullanıcı güncellendi')
            return redirect('dashboard:user_detail', user_id=user.id)
    else:
        form = UserEditForm(instance=user)
    
    context = {
        'form': form,
        'user': user,
    }
    
    return render(request, 'dashboard/user_edit.html', context)


@staff_member_required
def orders_list(request):
    """Orders management"""
    orders = Order.objects.select_related('user').prefetch_related('items').order_by('-created_at')
    
    # Filters
    status = request.GET.get('status')
    if status:
        orders = orders.filter(status=status)
    
    payment_method = request.GET.get('payment_method')
    if payment_method:
        orders = orders.filter(payment_method=payment_method)
    
    search_query = request.GET.get('q')
    if search_query:
        orders = orders.filter(
            Q(order_number__icontains=search_query) |
            Q(user__nickname__icontains=search_query)
        )
    
    # Date filter
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        orders = orders.filter(created_at__date__gte=date_from)
    if date_to:
        orders = orders.filter(created_at__date__lte=date_to)
    
    # Pagination
    paginator = Paginator(orders, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'orders': page_obj,
        'status': status,
        'payment_method': payment_method,
        'search_query': search_query,
        'date_from': date_from,
        'date_to': date_to,
        'status_choices': Order.STATUS_CHOICES,
        'payment_method_choices': Order.PAYMENT_METHODS,
    }
    
    return render(request, 'dashboard/orders_list.html', context)


@staff_member_required
def order_detail(request, order_id):
    """Order detail view"""
    order = get_object_or_404(
        Order.objects.select_related('user').prefetch_related('items', 'status_history'),
        id=order_id
    )
    
    context = {
        'order': order,
    }
    
    return render(request, 'dashboard/order_detail.html', context)


@staff_member_required
@require_http_methods(["POST"])
def update_order_status(request, order_id):
    """Update order status"""
    order = get_object_or_404(Order, id=order_id)
    new_status = request.POST.get('status')
    
    if new_status in dict(Order.STATUS_CHOICES):
        old_status = order.status
        order.status = new_status
        order.save()
        
        # Log the status change
        from common.utils import create_audit_log, get_client_ip
        create_audit_log(
            action='ORDER_STATUS_CHANGE',
            user=request.user,
            ip_address=get_client_ip(request),
            description=f'Order {order.order_number} status changed from {old_status} to {new_status}',
            content_object=order
        )
        
        messages.success(request, f'Sipariş durumu güncellendi: {order.get_status_display()}')
    else:
        messages.error(request, 'Geçersiz durum')
    
    return redirect('dashboard:order_detail', order_id=order.id)


@staff_member_required
def payment_proofs_list(request):
    """Payment proofs management"""
    proofs = PaymentProof.objects.select_related('order__user').order_by('-uploaded_at')
    
    # Filters
    approved = request.GET.get('approved')
    if approved == 'yes':
        proofs = proofs.filter(is_approved=True)
    elif approved == 'no':
        proofs = proofs.filter(is_approved=False)
    
    # Pagination
    paginator = Paginator(proofs, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'payment_proofs': page_obj,
        'approved': approved,
    }
    
    return render(request, 'dashboard/payment_proofs_list.html', context)


@staff_member_required
@require_http_methods(["POST"])
def approve_payment_proof(request, proof_id):
    """Approve/reject payment proof"""
    proof = get_object_or_404(PaymentProof, id=proof_id)
    action = request.POST.get('action')
    
    if action == 'approve':
        proof.is_approved = True
        proof.approved_by = request.user
        proof.approved_at = timezone.now()
        proof.save()
        
        # Update order status
        if proof.order.status == 'UNDER_REVIEW':
            proof.order.status = 'PREPARING'
            proof.order.save()
        
        # Log the approval
        from common.utils import create_audit_log, get_client_ip
        create_audit_log(
            action='PAYMENT_PROOF_APPROVE',
            user=request.user,
            ip_address=get_client_ip(request),
            description=f'Payment proof approved for order {proof.order.order_number}',
            content_object=proof.order
        )
        
        messages.success(request, 'Ödeme kanıtı onaylandı')
    
    elif action == 'reject':
        rejection_reason = request.POST.get('rejection_reason', '')
        proof.is_approved = False
        proof.rejection_reason = rejection_reason
        proof.save()
        
        # Revert order status
        proof.order.status = 'PENDING_PAYMENT'
        proof.order.save()
        
        # Log the rejection
        from common.utils import create_audit_log, get_client_ip
        create_audit_log(
            action='PAYMENT_PROOF_REJECT',
            user=request.user,
            ip_address=get_client_ip(request),
            description=f'Payment proof rejected for order {proof.order.order_number}',
            content_object=proof.order
        )
        
        messages.success(request, 'Ödeme kanıtı reddedildi')
    
    return redirect('dashboard:payment_proofs_list')


@staff_member_required
def products_list(request):
    """Products management"""
    products = Product.objects.select_related('category').annotate(
        order_count=Count('orderitem')
    ).order_by('-created_at')
    
    # Filters
    category = request.GET.get('category')
    if category:
        products = products.filter(category__slug=category)
    
    is_active = request.GET.get('active')
    if is_active == 'yes':
        products = products.filter(is_active=True)
    elif is_active == 'no':
        products = products.filter(is_active=False)
    
    stock_status = request.GET.get('stock')
    if stock_status == 'low':
        products = products.filter(stock_quantity__lte=5)
    elif stock_status == 'out':
        products = products.filter(stock_quantity=0)
    
    search_query = request.GET.get('q')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(sku__icontains=search_query)
        )
    
    # Pagination
    paginator = Paginator(products, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Categories for filter
    categories = Category.objects.filter(is_active=True)
    
    context = {
        'products': page_obj,
        'categories': categories,
        'category': category,
        'is_active': is_active,
        'stock_status': stock_status,
        'search_query': search_query,
    }
    
    return render(request, 'dashboard/products_list.html', context)


@staff_member_required
def product_quick_edit(request, product_id):
    """Quick edit product (price, stock, status)"""
    product = get_object_or_404(Product, id=product_id)
    
    if request.method == 'POST':
        form = ProductQuickEditForm(request.POST, instance=product)
        if form.is_valid():
            form.save()
            
            # Log the action
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='PRODUCT_UPDATE',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'Product {product.name} quick edited',
                content_object=product
            )
            
            messages.success(request, 'Ürün güncellendi')
            return redirect('dashboard:products_list')
    else:
        form = ProductQuickEditForm(instance=product)
    
    context = {
        'form': form,
        'product': product,
    }
    
    return render(request, 'dashboard/product_quick_edit.html', context)


@staff_member_required
def ip_bans_list(request):
    """IP bans management"""
    bans = IPBan.objects.select_related('created_by').order_by('-created_at')
    
    # Filter by active status
    is_active = request.GET.get('active')
    if is_active == 'yes':
        bans = bans.filter(is_active=True)
    elif is_active == 'no':
        bans = bans.filter(is_active=False)
    
    # Pagination
    paginator = Paginator(bans, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'ip_bans': page_obj,
        'is_active': is_active,
    }
    
    return render(request, 'dashboard/ip_bans_list.html', context)


@staff_member_required
def ip_ban_create(request):
    """Create IP ban"""
    if request.method == 'POST':
        form = IPBanForm(request.POST)
        if form.is_valid():
            ban = form.save(commit=False)
            ban.created_by = request.user
            ban.save()
            
            # Log the ban
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='IP_BAN',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'IP ban created for {ban.ip_address}/{ban.cidr_mask}',
                content_object=ban
            )
            
            messages.success(request, 'IP banı oluşturuldu')
            return redirect('dashboard:ip_bans_list')
    else:
        form = IPBanForm()
    
    context = {
        'form': form,
    }
    
    return render(request, 'dashboard/ip_ban_form.html', context)


@staff_member_required
@require_http_methods(["POST"])
def ip_ban_toggle(request, ban_id):
    """Toggle IP ban active status"""
    ban = get_object_or_404(IPBan, id=ban_id)
    
    ban.is_active = not ban.is_active
    ban.save()
    
    action = 'activated' if ban.is_active else 'deactivated'
    messages.success(request, f'IP banı {action}')
    
    return redirect('dashboard:ip_bans_list')


@staff_member_required
def audit_logs(request):
    """Audit logs view"""
    logs = AuditLog.objects.select_related('user').order_by('-timestamp')
    
    # Filters
    action = request.GET.get('action')
    if action:
        logs = logs.filter(action=action)
    
    user_id = request.GET.get('user')
    if user_id:
        logs = logs.filter(user_id=user_id)
    
    ip_address = request.GET.get('ip')
    if ip_address:
        logs = logs.filter(ip_address=ip_address)
    
    # Date filter
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        logs = logs.filter(timestamp__date__gte=date_from)
    if date_to:
        logs = logs.filter(timestamp__date__lte=date_to)
    
    # Pagination
    paginator = Paginator(logs, 100)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Available actions for filter
    actions = AuditLog.objects.values_list('action', flat=True).distinct()
    
    context = {
        'logs': page_obj,
        'actions': actions,
        'action': action,
        'user_id': user_id,
        'ip_address': ip_address,
        'date_from': date_from,
        'date_to': date_to,
    }
    
    return render(request, 'dashboard/audit_logs.html', context)


@staff_member_required
def analytics(request):
    """Analytics dashboard"""
    # Date range
    end_date = timezone.now().date()
    start_date = end_date - timedelta(days=30)
    
    # Sales analytics
    daily_sales = []
    current_date = start_date
    while current_date <= end_date:
        daily_total = Order.objects.filter(
            status='COMPLETED',
            created_at__date=current_date
        ).aggregate(total=Sum('total'))['total'] or 0
        
        daily_sales.append({
            'date': current_date.strftime('%Y-%m-%d'),
            'total': float(daily_total)
        })
        current_date += timedelta(days=1)
    
    # Top products
    top_products = Product.objects.annotate(
        order_count=Count('orderitem'),
        revenue=Sum('orderitem__total_price')
    ).filter(order_count__gt=0).order_by('-revenue')[:10]
    
    # User registration stats
    daily_registrations = []
    current_date = start_date
    while current_date <= end_date:
        count = User.objects.filter(created_at__date=current_date).count()
        daily_registrations.append({
            'date': current_date.strftime('%Y-%m-%d'),
            'count': count
        })
        current_date += timedelta(days=1)
    
    # Order status distribution
    status_distribution = []
    for status_code, status_name in Order.STATUS_CHOICES:
        count = Order.objects.filter(status=status_code).count()
        status_distribution.append({
            'status': status_name,
            'count': count
        })
    
    context = {
        'daily_sales': daily_sales,
        'top_products': top_products,
        'daily_registrations': daily_registrations,
        'status_distribution': status_distribution,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render(request, 'dashboard/analytics.html', context)


@staff_member_required
def coupons_list(request):
    """Coupons management"""
    coupons = Coupon.objects.order_by('-created_at')
    
    # Filters
    is_active = request.GET.get('active')
    if is_active == 'yes':
        coupons = coupons.filter(is_active=True)
    elif is_active == 'no':
        coupons = coupons.filter(is_active=False)
    
    # Pagination
    paginator = Paginator(coupons, 50)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'coupons': page_obj,
        'is_active': is_active,
    }
    
    return render(request, 'dashboard/coupons_list.html', context)