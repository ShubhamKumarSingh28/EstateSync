from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db.models import Q
from django.db.models.functions import Lower
from datetime import date
from decimal import Decimal

class Property(models.Model):
    PROPERTY_TYPES = [
        ('APARTMENT', 'Apartment'),
        ('HOUSE', 'House'),
        ('OFFICE', 'Office'),
    ]
    
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    type = models.CharField(max_length=20, choices=PROPERTY_TYPES)
    image = models.ImageField(upload_to='property_images/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = 'Properties'


class PropertyImage(models.Model):
    property = models.ForeignKey(Property, related_name='images', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='property_images/')
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.property.name} - Image {self.id}"

    class Meta:
        ordering = ['uploaded_at']


class Unit(models.Model):
    property = models.ForeignKey(Property, related_name='units', on_delete=models.CASCADE)
    unit_number = models.CharField(max_length=50)
    bedrooms = models.PositiveIntegerField(default=1)
    bathrooms = models.DecimalField(max_digits=3, decimal_places=1, default=1.0)
    rent_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.property.name} - {self.unit_number}"

    class Meta:
        unique_together = ('property', 'unit_number')


class Tenant(models.Model):
    user = models.OneToOneField(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='tenant_profile', unique=True)
    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=80, blank=True)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    id_proof = models.FileField(upload_to='id_proofs/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()


class Lease(models.Model):
    STATUS_CHOICES = [
        ('ACTIVE', 'Active'),
        ('EXPIRED', 'Expired'),
    ]
    
    unit = models.ForeignKey(Unit, related_name='leases', on_delete=models.PROTECT)
    tenant = models.ForeignKey(Tenant, related_name='leases', on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField()
    monthly_rent = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='ACTIVE')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['unit', 'start_date', 'end_date']),
        ]

    def __str__(self):
        return f"{self.unit} - {self.tenant} ({self.start_date} to {self.end_date})"

    def clean(self):
        if self.end_date <= self.start_date:
            raise ValidationError('End date must be after start date.')
        
        # Check for overlapping leases on the same unit
        overlapping = Lease.objects.filter(unit=self.unit).exclude(pk=self.pk)
        for other in overlapping:
            # Allow edge-touch: self.end_date == other.start_date OR self.start_date == other.end_date
            if self.end_date == other.start_date or self.start_date == other.end_date:
                continue
            # Check for overlap
            if not (self.end_date <= other.start_date or self.start_date >= other.end_date):
                raise ValidationError('Overlapping lease exists for this unit.')

    def set_status_today(self):
        today = date.today()
        if self.start_date <= today <= self.end_date:
            self.status = 'ACTIVE'
        else:
            self.status = 'EXPIRED'

    def save(self, *args, **kwargs):
        self.full_clean()
        self.set_status_today()
        super().save(*args, **kwargs)


class Payment(models.Model):
    PAYMENT_METHODS = [
        ('CASH', 'Cash'),
        ('UPI', 'UPI'),
        ('CARD', 'Card'),
        ('OTHER', 'Other'),
    ]
    
    lease = models.ForeignKey(Lease, related_name='payments', on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    date = models.DateField()
    method = models.CharField(max_length=10, choices=PAYMENT_METHODS, default='CASH')
    reference = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.lease.tenant} - {self.amount} on {self.date}"

    def clean(self):
        if self.amount <= 0:
            raise ValidationError('Payment amount must be greater than zero.')

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-date', '-id']
        indexes = [
            models.Index(fields=['lease', 'date']),
        ]


class RentalRequest(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]
    
    unit = models.ForeignKey(Unit, related_name='rental_requests', on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name='rental_requests', on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='PENDING')
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.unit}"

    class Meta:
        ordering = ['-created_at']


class MaintenanceTicket(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('IN_PROGRESS', 'In Progress'),
        ('COMPLETED', 'Completed'),
    ]
    PRIORITY_CHOICES = [
        ('LOW', 'Low'),
        ('MEDIUM', 'Medium'),
        ('HIGH', 'High'),
    ]
    
    unit = models.ForeignKey(Unit, related_name='tickets', on_delete=models.PROTECT)
    created_by = models.ForeignKey(Tenant, related_name='tickets', on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=120)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    assigned_to = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_tickets')
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='MEDIUM')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.unit} - {self.title}"

    def clean(self):
        unit = getattr(self, 'unit', None)
        if unit and self.status != 'COMPLETED':
            existing = MaintenanceTicket.objects.filter(
                unit=unit,
                title=self.title
            ).exclude(pk=self.pk).exclude(status='COMPLETED')
            if existing.exists():
                raise ValidationError('A non-completed ticket with this title already exists for this unit.')

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['unit', 'status']),
            models.Index(fields=['assigned_to', 'status']),
            models.Index(fields=['created_at']),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower('title'), 'unit',
                condition=Q(status__in=['PENDING', 'IN_PROGRESS']),
                name='uniq_open_ticket_unit_title_ci',
            )
        ]
