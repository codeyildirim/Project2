from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.db.models import Q
from catalog.models import Product
from .models import ProductReview, ProductNote, ProductImage
from .forms import ProductReviewForm, ProductNoteForm


@staff_member_required
def product_moderation_list(request):
    """List products for moderation"""
    products = Product.objects.select_related('category').prefetch_related(
        'admin_notes', 'admin_review'
    ).order_by('-created_at')
    
    # Filter by search
    search_query = request.GET.get('q')
    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) |
            Q(sku__icontains=search_query)
        )
    
    # Filter by status
    review_status = request.GET.get('review_status')
    if review_status == 'with_review':
        products = products.filter(admin_review__isnull=False)
    elif review_status == 'without_review':
        products = products.filter(admin_review__isnull=True)
    
    note_status = request.GET.get('note_status')
    if note_status == 'with_notes':
        products = products.filter(admin_notes__isnull=False).distinct()
    elif note_status == 'unresolved_notes':
        products = products.filter(admin_notes__is_resolved=False).distinct()
    
    context = {
        'products': products,
        'search_query': search_query,
        'review_status': review_status,
        'note_status': note_status,
    }
    
    return render(request, 'moderation/product_list.html', context)


@staff_member_required
def product_moderation_detail(request, product_id):
    """Product moderation detail"""
    product = get_object_or_404(
        Product.objects.prefetch_related('admin_notes', 'moderation_images'),
        id=product_id
    )
    
    try:
        review = ProductReview.objects.get(product=product)
    except ProductReview.DoesNotExist:
        review = None
    
    notes = product.admin_notes.all()
    images = product.moderation_images.all()
    
    context = {
        'product': product,
        'review': review,
        'notes': notes,
        'images': images,
    }
    
    return render(request, 'moderation/product_detail.html', context)


@staff_member_required
def product_review_create(request, product_id):
    """Create or edit product review"""
    product = get_object_or_404(Product, id=product_id)
    
    try:
        review = ProductReview.objects.get(product=product)
        is_edit = True
    except ProductReview.DoesNotExist:
        review = None
        is_edit = False
    
    if request.method == 'POST':
        form = ProductReviewForm(request.POST, instance=review)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.author = request.user
            review.save()
            
            action = 'güncellendi' if is_edit else 'oluşturuldu'
            messages.success(request, f'Ürün incelemesi {action}')
            
            # Log the action
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='PRODUCT_REVIEW_CREATE' if not is_edit else 'PRODUCT_REVIEW_UPDATE',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'Product review {action} for {product.name}',
                content_object=product
            )
            
            return redirect('moderation:product_detail', product_id=product.id)
    else:
        form = ProductReviewForm(instance=review)
    
context = {
        'form': form,
        'product': product,
        'review': review,
        'is_edit': is_edit,
    }
    
    return render(request, 'moderation/product_review_form.html', context)


@staff_member_required
def product_note_create(request, product_id):
    """Create product note"""
    product = get_object_or_404(Product, id=product_id)
    
    if request.method == 'POST':
        form = ProductNoteForm(request.POST)
        if form.is_valid():
            note = form.save(commit=False)
            note.product = product
            note.author = request.user
            note.save()
            
            messages.success(request, 'Ürün notu eklendi')
            
            # Log the action
            from common.utils import create_audit_log, get_client_ip
            create_audit_log(
                action='PRODUCT_NOTE_CREATE',
                user=request.user,
                ip_address=get_client_ip(request),
                description=f'Product note created for {product.name}',
                content_object=product
            )
            
            return redirect('moderation:product_detail', product_id=product.id)
    else:
        form = ProductNoteForm()
    
    context = {
        'form': form,
        'product': product,
    }
    
    return render(request, 'moderation/product_note_form.html', context)


@staff_member_required
def product_note_edit(request, note_id):
    """Edit product note"""
    note = get_object_or_404(ProductNote, id=note_id)
    
    if request.method == 'POST':
        form = ProductNoteForm(request.POST, instance=note)
        if form.is_valid():
            form.save()
            messages.success(request, 'Ürün notu güncellendi')
            return redirect('moderation:product_detail', product_id=note.product.id)
    else:
        form = ProductNoteForm(instance=note)
    
    context = {
        'form': form,
        'product': note.product,
        'note': note,
        'is_edit': True,
    }
    
    return render(request, 'moderation/product_note_form.html', context)


@staff_member_required
@require_http_methods(["POST"])
def product_note_resolve(request, note_id):
    """Mark note as resolved"""
    note = get_object_or_404(ProductNote, id=note_id)
    
    if not note.is_resolved:
        note.mark_resolved(request.user)
        messages.success(request, 'Not çözüldü olarak işaretlendi')
    else:
        note.is_resolved = False
        note.resolved_at = None
        note.resolved_by = None
        note.save()
        messages.success(request, 'Not çözülmemiş olarak işaretlendi')
    
    return redirect('moderation:product_detail', product_id=note.product.id)


@staff_member_required
@require_http_methods(["POST"])
def product_note_delete(request, note_id):
    """Delete product note"""
    note = get_object_or_404(ProductNote, id=note_id)
    product_id = note.product.id
    
    note.delete()
    messages.success(request, 'Ürün notu silindi')
    
    return redirect('moderation:product_detail', product_id=product_id)


@staff_member_required
@require_http_methods(["POST"])
def product_review_delete(request, product_id):
    """Delete product review"""
    product = get_object_or_404(Product, id=product_id)
    
    try:
        review = ProductReview.objects.get(product=product)
        review.delete()
        messages.success(request, 'Ürün incelemesi silindi')
    except ProductReview.DoesNotExist:
        messages.error(request, 'İnceleme bulunamadı')
    
    return redirect('moderation:product_detail', product_id=product.id)


@staff_member_required
def notes_dashboard(request):
    """Notes dashboard"""
    # Get unresolved notes by priority
    unresolved_notes = ProductNote.objects.filter(
        is_resolved=False
    ).select_related('product', 'author').order_by('-priority', '-created_at')
    
    # Filter by type
    note_type = request.GET.get('type')
    if note_type:
        unresolved_notes = unresolved_notes.filter(note_type=note_type)
    
    # Filter by priority
    priority = request.GET.get('priority')
    if priority:
        unresolved_notes = unresolved_notes.filter(priority=priority)
    
    # Get stats
    stats = {
        'total_notes': ProductNote.objects.count(),
        'unresolved_notes': ProductNote.objects.filter(is_resolved=False).count(),
        'high_priority_notes': ProductNote.objects.filter(
            is_resolved=False, 
            priority__gte=4
        ).count(),
        'products_with_reviews': ProductReview.objects.filter(is_published=True).count(),
    }
    
    context = {
        'unresolved_notes': unresolved_notes,
        'stats': stats,
        'note_type': note_type,
        'priority': priority,
        'note_types': ProductNote.NOTE_TYPES,
    }
    
    return render(request, 'moderation/notes_dashboard.html', context)


@staff_member_required
def reviews_dashboard(request):
    """Reviews dashboard"""
    reviews = ProductReview.objects.select_related('product', 'author').order_by('-created_at')
    
    # Filter by published status
    published = request.GET.get('published')
    if published == 'yes':
        reviews = reviews.filter(is_published=True)
    elif published == 'no':
        reviews = reviews.filter(is_published=False)
    
    # Filter by rating
    rating = request.GET.get('rating')
    if rating:
        reviews = reviews.filter(rating=rating)
    
    context = {
        'reviews': reviews,
        'published': published,
        'rating': rating,
    }
    
    return render(request, 'moderation/reviews_dashboard.html', context)