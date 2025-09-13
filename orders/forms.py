from django import forms
from django.core.exceptions import ValidationError
from common.models import City
from .models import Address, PaymentInformation


class AddressForm(forms.ModelForm):
    """Address form"""
    
    class Meta:
        model = Address
        fields = [
            'title', 'first_name', 'last_name', 'phone', 
            'city', 'district', 'address_line', 'postal_code', 'is_default'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ev, İş, vb.'
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Adınız'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Soyadınız'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '0555 123 4567'
            }),
            'city': forms.Select(attrs={
                'class': 'form-control'
            }),
            'district': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'İlçe'
            }),
            'address_line': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Mahalle, sokak, bina no, daire no'
            }),
            'postal_code': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Posta kodu (isteğe bağlı)'
            }),
            'is_default': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['city'].queryset = City.objects.filter(is_active=True)
        self.fields['city'].empty_label = 'Şehir seçin'


class CheckoutForm(forms.Form):
    """Checkout form"""
    
    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        
        # Address selection
        addresses = Address.objects.filter(user=user)
        if addresses.exists():
            self.fields['address'] = forms.ModelChoiceField(
                queryset=addresses,
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
                empty_label=None,
                initial=addresses.filter(is_default=True).first() or addresses.first()
            )
        else:
            # If no addresses, show address form fields
            self.fields.update({
                'first_name': forms.CharField(
                    max_length=50,
                    widget=forms.TextInput(attrs={
                        'class': 'form-control',
                        'placeholder': 'Adınız'
                    })
                ),
                'last_name': forms.CharField(
                    max_length=50,
                    widget=forms.TextInput(attrs={
                        'class': 'form-control',
                        'placeholder': 'Soyadınız'
                    })
                ),
                'phone': forms.CharField(
                    max_length=20,
                    widget=forms.TextInput(attrs={
                        'class': 'form-control',
                        'placeholder': '0555 123 4567'
                    })
                ),
                'city': forms.ModelChoiceField(
                    queryset=City.objects.filter(is_active=True),
                    widget=forms.Select(attrs={'class': 'form-control'}),
                    empty_label='Şehir seçin'
                ),
                'district': forms.CharField(
                    max_length=100,
                    widget=forms.TextInput(attrs={
                        'class': 'form-control',
                        'placeholder': 'İlçe'
                    })
                ),
                'address_line': forms.CharField(
                    widget=forms.Textarea(attrs={
                        'class': 'form-control',
                        'rows': 3,
                        'placeholder': 'Mahalle, sokak, bina no, daire no'
                    })
                ),
                'postal_code': forms.CharField(
                    max_length=10,
                    required=False,
                    widget=forms.TextInput(attrs={
                        'class': 'form-control',
                        'placeholder': 'Posta kodu (isteğe bağlı)'
                    })
                ),
            })
        
        # Payment method
        payment_methods = PaymentInformation.objects.filter(is_active=True)
        self.fields['payment_method'] = forms.ModelChoiceField(
            queryset=payment_methods,
            widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
            empty_label=None,
            to_field_name='payment_method'
        )
        
        # Notes
        self.fields['notes'] = forms.CharField(
            required=False,
            widget=forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Sipariş notlarınız (isteğe bağlı)'
            })
        )
    
    def clean(self):
        cleaned_data = super().clean()
        
        # Create address snapshot
        if 'address' in self.fields:
            # Existing address selected
            address = cleaned_data.get('address')
            if address:
                cleaned_data['address_snapshot'] = {
                    'title': address.title,
                    'first_name': address.first_name,
                    'last_name': address.last_name,
                    'phone': address.phone,
                    'city': address.city.name,
                    'district': address.district,
                    'address_line': address.address_line,
                    'postal_code': address.postal_code,
                }
        else:
            # New address entered
            cleaned_data['address_snapshot'] = {
                'title': 'Teslimat Adresi',
                'first_name': cleaned_data.get('first_name', ''),
                'last_name': cleaned_data.get('last_name', ''),
                'phone': cleaned_data.get('phone', ''),
                'city': cleaned_data.get('city').name if cleaned_data.get('city') else '',
                'district': cleaned_data.get('district', ''),
                'address_line': cleaned_data.get('address_line', ''),
                'postal_code': cleaned_data.get('postal_code', ''),
            }
        
        return cleaned_data


class PaymentProofForm(forms.ModelForm):
    """Payment proof upload form"""
    
    class Meta:
        model = PaymentProof
        fields = ['file']
        widgets = {
            'file': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*,.pdf'
            })
        }
    
    def clean_file(self):
        file = self.cleaned_data.get('file')
        
        if file:
            # Check file size (max 10MB)
            if file.size > 10 * 1024 * 1024:
                raise ValidationError('Dosya boyutu 10MB\'dan büyük olamaz')
            
            # Check file type
            allowed_types = [
                'image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp',
                'application/pdf'
            ]
            
            if file.content_type not in allowed_types:
                raise ValidationError('Sadece resim dosyaları (.jpg, .png, .gif, .webp) ve PDF dosyaları yükleyebilirsiniz')
        
        return file