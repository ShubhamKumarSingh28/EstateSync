from django.contrib import admin
from .models import Property, Unit, Tenant, Lease, Payment, MaintenanceTicket, PropertyImage


class PropertyImageInline(admin.TabularInline):
    model = PropertyImage
    extra = 3
    fields = ['image', 'caption']


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ['name', 'type', 'city', 'state', 'created_at']
    list_filter = ['type', 'city']
    search_fields = ['name', 'city', 'address']
    inlines = [PropertyImageInline]


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ['unit_number', 'property', 'bedrooms', 'bathrooms', 'rent_amount', 'is_active']
    list_filter = ['is_active', 'property']
    search_fields = ['unit_number', 'property__name']


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ['first_name', 'last_name', 'email', 'phone', 'user', 'created_at']
    list_filter = ['created_at']
    search_fields = ['first_name', 'last_name', 'email', 'phone']
    readonly_fields = ['created_at', 'updated_at']
    
    def get_readonly_fields(self, request, obj=None):
        if obj and obj.user:
            return self.readonly_fields + ['user']
        return self.readonly_fields


@admin.register(Lease)
class LeaseAdmin(admin.ModelAdmin):
    list_display = ('id', 'unit', 'tenant', 'start_date', 'end_date', 'status', 'monthly_rent')
    list_filter = ('status', 'unit__property')
    search_fields = ('unit__unit_number', 'tenant__first_name', 'tenant__last_name')
    readonly_fields = ['created_at', 'updated_at']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'lease', 'amount', 'date', 'method', 'reference')
    list_filter = ('method', 'date')
    search_fields = ('reference', 'lease__tenant__first_name', 'lease__tenant__last_name')
    readonly_fields = ['created_at']


@admin.register(MaintenanceTicket)
class MaintenanceTicketAdmin(admin.ModelAdmin):
    list_display = ('id', 'unit', 'title', 'status', 'priority', 'assigned_to', 'created_at')
    list_filter = ('status', 'priority', 'unit__property', 'assigned_to')
    search_fields = ('title', 'description', 'unit__unit_number', 'unit__property__name')
    readonly_fields = ['created_at', 'created_by']
