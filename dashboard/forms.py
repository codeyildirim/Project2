from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone
from common.models import IPBan, City
from catalog.models import Product

User = get_user_model()


class IPBanForm(forms.ModelForm):
    """IP ban form"""
    
    class Meta:
        model = IPBan
        fields = ['ip_address', 'cidr_mask', 'ban_type', 'reason', 'expires_at']
        widgets = {
            'ip_address': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '192.168.1.1'
            }),
            'cidr_mask': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'max': 32,
                'value': 32
            }),
            'ban_type': forms.Select(attrs={
                'class': 'form-control'
            }),
            'reason': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ban nedeni'
            }),
            'expires_at': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
        }
        
    def clean(self):
        cleaned_data = super().clean()
        ban_type = cleaned_data.get('ban_type')
        expires_at = cleaned_data.get('expires_at')
        
        if ban_type == 'TEMPORARY' and not expires_at:
            raise forms.ValidationError('Geçici ban için bitiş tarihi gerekli')
        
        if expires_at and expires_at <= timezone.now():
            raise forms.ValidationError('Bitiş tarihi gelecekte olmalıdır')
        
        return cleaned_data


class UserEditForm(forms.ModelForm):
    """User edit form for admin"""
    
    class Meta:
        model = User
        fields = ['nickname', 'city', 'is_active', 'is_banned', 'ban_reason']
        widgets = {
            'nickname': forms.TextInput(attrs={
                'class': 'form-control'
            }),
            'city': forms.Select(attrs={
                'class': 'form-control'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'is_banned': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'ban_reason': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['city'].queryset = City.objects.filter(is_active=True)


class ProductQuickEditForm(forms.ModelForm):
    """Quick product edit form"""
    
    class Meta:
        model = Product
        fields = ['price', 'stock_quantity', 'is_active', 'is_featured']
        widgets = {
            'price': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0'
            }),
            'stock_quantity': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': '0'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'is_featured': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }


class DateRangeForm(forms.Form):
    """Date range filter form"""
    
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        date_from = cleaned_data.get('date_from')
        date_to = cleaned_data.get('date_to')
        
        if date_from and date_to and date_from > date_to:
            raise forms.ValidationError('Başlangıç tarihi bitiş tarihinden büyük olamaz')
        
        return cleaned_data