from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Property, Unit, Tenant, Lease, Payment, MaintenanceTicket
from datetime import date


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Remove all help_text
        self.fields['username'].help_text = None
        self.fields['email'].help_text = None
        self.fields['password1'].help_text = None
        self.fields['password2'].help_text = None

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user


class PropertyForm(forms.ModelForm):
    class Meta:
        model = Property
        fields = ['name', 'address', 'city', 'state', 'type', 'image']


class UnitForm(forms.ModelForm):
    class Meta:
        model = Unit
        fields = ['property', 'unit_number', 'bedrooms', 'bathrooms', 'rent_amount', 'is_active']


class TenantForm(forms.ModelForm):
    unit = forms.ModelChoiceField(queryset=Unit.objects.none(), required=False, help_text='Assign property to tenant')
    start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}), help_text='Lease start date')
    end_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}), help_text='Lease end date')
    monthly_rent = forms.DecimalField(required=False, max_digits=10, decimal_places=2, help_text='Monthly rent amount')

    class Meta:
        model = Tenant
        fields = ['user', 'first_name', 'last_name', 'email', 'phone', 'id_proof']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.db.models import Exists, OuterRef
        today = date.today()
        
        self.fields['unit'].queryset = Unit.objects.filter(~Exists(
            Lease.objects.filter(
                unit=OuterRef('pk'),
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
        )).select_related('property')
        self.fields['unit'].label_from_instance = lambda obj: f"{obj.property.name} - {obj.unit_number} (₹{obj.rent_amount})"

    def clean(self):
        cleaned = super().clean()
        unit = cleaned.get('unit')
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        monthly_rent = cleaned.get('monthly_rent')

        if unit:
            if not start_date:
                raise forms.ValidationError('Start date is required when assigning a unit.')
            if not end_date:
                raise forms.ValidationError('End date is required when assigning a unit.')
            if not monthly_rent:
                raise forms.ValidationError('Monthly rent is required when assigning a unit.')
            if start_date and end_date and end_date <= start_date:
                raise forms.ValidationError('End date must be after start date.')

        return cleaned


class TenantSelfForm(forms.ModelForm):
    class Meta:
        model = Tenant
        fields = ['phone', 'id_proof']


class LeaseForm(forms.ModelForm):
    class Meta:
        model = Lease
        fields = ['unit', 'tenant', 'start_date', 'end_date', 'monthly_rent']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def clean(self):
        cleaned = super().clean()
        unit = cleaned.get('unit')
        start_date = cleaned.get('start_date')
        end_date = cleaned.get('end_date')
        
        if start_date and end_date:
            if end_date <= start_date:
                raise forms.ValidationError('End date must be after start date.')
            
            if unit:
                # Check for overlapping leases
                overlapping = Lease.objects.filter(unit=unit)
                if self.instance.pk:
                    overlapping = overlapping.exclude(pk=self.instance.pk)
                
                for other in overlapping:
                    # Allow edge-touching (one ends exactly when another starts)
                    if end_date == other.start_date or start_date == other.end_date:
                        continue
                    # Check for overlap
                    if not (end_date <= other.start_date or start_date >= other.end_date):
                        raise forms.ValidationError(
                            f'This unit already has a lease from {other.start_date} to {other.end_date}. '
                            f'Cannot create overlapping lease.'
                        )
        
        return cleaned


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ['lease', 'amount', 'date', 'method', 'reference', 'notes']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
        }


class MaintenanceTicketForm(forms.ModelForm):
    class Meta:
        model = MaintenanceTicket
        fields = ['unit', 'title', 'description', 'priority']

    def __init__(self, *args, **kwargs):
        tenant = kwargs.pop('tenant', None)
        super().__init__(*args, **kwargs)
        if tenant:
            today = date.today()
            active_leases = Lease.objects.filter(
                tenant=tenant,
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
            unit_ids = active_leases.values_list('unit_id', flat=True)
            self.fields['unit'].queryset = Unit.objects.filter(id__in=unit_ids)

    def clean(self):
        cleaned = super().clean()
        unit = cleaned.get('unit')
        if unit and unit not in self.fields['unit'].queryset:
            raise forms.ValidationError("Invalid unit for this tenant.")
        return cleaned


class MaintenanceAssignForm(forms.ModelForm):
    class Meta:
        model = MaintenanceTicket
        fields = ['status', 'assigned_to', 'priority']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.contrib.auth.models import User
        from django.db.models import Q
        self.fields['assigned_to'].queryset = User.objects.filter(
            Q(is_staff=True) | Q(groups__name='MANAGER')
        ).distinct()


class LeaseRenewForm(forms.Form):
    new_start_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    new_end_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    new_monthly_rent = forms.DecimalField(max_digits=10, decimal_places=2)

    def __init__(self, *args, **kwargs):
        self.old_lease = kwargs.pop('old_lease', None)
        super().__init__(*args, **kwargs)
        if self.old_lease:
            self.fields['new_monthly_rent'].initial = self.old_lease.monthly_rent

    def clean(self):
        cleaned = super().clean()
        new_start = cleaned.get('new_start_date')
        new_end = cleaned.get('new_end_date')

        if new_start and new_end:
            if new_end <= new_start:
                raise forms.ValidationError('End date must be after start date.')

            if self.old_lease and new_start != self.old_lease.end_date:
                raise forms.ValidationError('New start date must equal old lease end date (edge-touch continuation).')

            if self.old_lease:
                overlapping = Lease.objects.filter(unit=self.old_lease.unit).exclude(pk=self.old_lease.pk)
                for other in overlapping:
                    if new_end == other.start_date or new_start == other.end_date:
                        continue
                    if not (new_end <= other.start_date or new_start >= other.end_date):
                        raise forms.ValidationError('Overlapping lease exists for this unit.')

        return cleaned
