from django import forms
from .models import ProductReview, ProductNote


class ProductReviewForm(forms.ModelForm):
    """Product review form"""
    
    class Meta:
        model = ProductReview
        fields = [
            'title', 'content', 'rating', 'pros', 'cons', 
            'usage_tips', 'is_published'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'İnceleme başlığı'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 8,
                'placeholder': 'Detaylı inceleme içeriği (Markdown desteklenir)'
            }),
            'rating': forms.Select(
                choices=[(i, f'{i} Yıldız') for i in range(1, 6)],
                attrs={'class': 'form-control'}
            ),
            'pros': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Artıları (her satıra bir madde)'
            }),
            'cons': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Eksileri (her satıra bir madde)'
            }),
            'usage_tips': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Kullanım önerileri (her satıra bir madde)'
            }),
            'is_published': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }


class ProductNoteForm(forms.ModelForm):
    """Product note form"""
    
    class Meta:
        model = ProductNote
        fields = ['title', 'content', 'note_type', 'priority']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Not başlığı'
            }),
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Not içeriği'
            }),
            'note_type': forms.Select(attrs={
                'class': 'form-control'
            }),
            'priority': forms.Select(
                choices=[(i, f'Öncelik {i}') for i in range(1, 6)],
                attrs={'class': 'form-control'}
            ),
        }