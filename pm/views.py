from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView, TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.urls import reverse_lazy
from django.db.models import Q, Exists, OuterRef, Count, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponse
from datetime import date, timedelta
from decimal import Decimal
import csv
import calendar
import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .models import Property, Unit, Tenant, Lease, Payment, MaintenanceTicket, RentalRequest
from .forms import PropertyForm, UnitForm, TenantForm, TenantSelfForm, LeaseForm, PaymentForm, MaintenanceTicketForm, MaintenanceAssignForm, LeaseRenewForm
from django.contrib import messages
from django.http import HttpResponseForbidden
from .utils import month_range, month_total
from .csv_utils import sanitize_csv_value


class ManagerRequiredMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff or self.request.user.groups.filter(name='MANAGER').exists()


@login_required
def dashboard(request):
    context = {}
    today = date.today()
    
    # Check if user is manager
    is_manager = request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()
    context['is_manager'] = is_manager
    
    if is_manager:
        # Manager dashboard data
        context['total_properties'] = Property.objects.count()
        context['total_units'] = Unit.objects.count()
        context['active_leases'] = Lease.objects.filter(status='ACTIVE').count()
        
        # Vacant units
        active_lease = Lease.objects.filter(
            unit=OuterRef('pk'),
            status='ACTIVE',
            start_date__lte=today,
            end_date__gte=today
        )
        context['vacant_units'] = Unit.objects.filter(~Exists(active_lease)).count()
        
        # Recent payments
        context['recent_payments'] = Payment.objects.select_related(
            'lease__tenant', 'lease__unit__property'
        ).order_by('-date', '-id')[:5]
        
        # Open tickets
        context['open_tickets'] = MaintenanceTicket.objects.filter(
            status__in=['PENDING', 'IN_PROGRESS']
        ).select_related('unit__property', 'assigned_to').order_by('-created_at')[:5]
    
    return render(request, 'pm/dashboard.html', context)


def register(request):
    if request.method == 'POST':
        from .forms import SignupForm
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        from .forms import SignupForm
        form = SignupForm()
    return render(request, 'auth/register.html', {'form': form})


class PropertyListView(LoginRequiredMixin, ListView):
    model = Property
    template_name = 'pm/property_list.html'
    context_object_name = 'properties'

    def get_queryset(self):
        qs = Property.objects.all()
        q = self.request.GET.get('q')
        type_filter = self.request.GET.get('type')
        availability = self.request.GET.get('availability')
        
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(city__icontains=q))
        if type_filter:
            qs = qs.filter(type=type_filter)
        
        # Annotate with availability info
        today = date.today()
        properties = list(qs)
        
        for prop in properties:
            units = Unit.objects.filter(property=prop)
            prop.total_units = units.count()
            
            active_lease = Lease.objects.filter(
                unit=OuterRef('pk'),
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
            occupied = units.filter(Exists(active_lease)).count()
            prop.vacant_count = prop.total_units - occupied
            prop.has_vacant_units = prop.vacant_count > 0
        
        # Filter by availability
        if availability == 'available':
            properties = [p for p in properties if p.has_vacant_units]
        elif availability == 'occupied':
            properties = [p for p in properties if not p.has_vacant_units]
        
        return properties
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # For tenants, separate their properties from others
        is_manager = self.request.user.is_staff or self.request.user.groups.filter(name='MANAGER').exists()
        
        if not is_manager:
            try:
                tenant = Tenant.objects.get(user=self.request.user)
                today = date.today()
                
                # Get properties where tenant has active leases
                my_property_ids = Lease.objects.filter(
                    tenant=tenant,
                    status='ACTIVE',
                    start_date__lte=today,
                    end_date__gte=today
                ).values_list('unit__property_id', flat=True).distinct()
                
                all_properties = context['properties']
                context['my_properties'] = [p for p in all_properties if p.id in my_property_ids]
                context['other_properties'] = [p for p in all_properties if p.id not in my_property_ids]
                context['is_tenant'] = True
            except Tenant.DoesNotExist:
                context['is_tenant'] = False
        
        return context


class PropertyDetailView(LoginRequiredMixin, DetailView):
    model = Property
    template_name = 'pm/property_detail.html'
    context_object_name = 'property'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        property_obj = self.object
        
        # Get all units for this property
        units = Unit.objects.filter(property=property_obj)
        context['units'] = units
        context['units_count'] = units.count()
        
        # Calculate occupied units
        active_lease = Lease.objects.filter(
            unit=OuterRef('pk'),
            status='ACTIVE',
            start_date__lte=today,
            end_date__gte=today
        )
        occupied_units = units.filter(Exists(active_lease))
        context['occupied_count'] = occupied_units.count()
        context['vacant_count'] = context['units_count'] - context['occupied_count']
        
        # Mark each unit as occupied or not
        for unit in context['units']:
            unit.is_occupied = occupied_units.filter(pk=unit.pk).exists()
        
        return context


class PropertyCreateView(LoginRequiredMixin, ManagerRequiredMixin, CreateView):
    model = Property
    form_class = PropertyForm
    template_name = 'pm/form.html'
    success_url = reverse_lazy('property_list')


class PropertyUpdateView(LoginRequiredMixin, ManagerRequiredMixin, UpdateView):
    model = Property
    form_class = PropertyForm
    template_name = 'pm/form.html'
    success_url = reverse_lazy('property_list')


class PropertyDeleteView(LoginRequiredMixin, ManagerRequiredMixin, DeleteView):
    model = Property
    template_name = 'pm/confirm_delete.html'
    success_url = reverse_lazy('property_list')


class UnitListView(LoginRequiredMixin, ListView):
    model = Unit
    template_name = 'pm/unit_list.html'
    context_object_name = 'units'

    def get_queryset(self):
        qs = Unit.objects.select_related('property').all()
        available = self.request.GET.get('available')
        property_id = self.request.GET.get('property')
        
        if property_id:
            qs = qs.filter(property_id=property_id)
        
        today = date.today()
        active_lease = Lease.objects.filter(
            unit=OuterRef('pk'),
            status='ACTIVE',
            start_date__lte=today,
            end_date__gte=today
        )
        
        if available == 'true':
            qs = qs.filter(~Exists(active_lease))
        elif available == 'false':
            qs = qs.filter(Exists(active_lease))
        
        # Annotate occupancy status
        units = list(qs)
        occupied_units = qs.filter(Exists(active_lease))
        for unit in units:
            unit.is_occupied = occupied_units.filter(pk=unit.pk).exists()
        
        return units
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['properties'] = Property.objects.all()
        
        # For tenants, mark their units
        is_manager = self.request.user.is_staff or self.request.user.groups.filter(name='MANAGER').exists()
        if not is_manager:
            try:
                tenant = Tenant.objects.get(user=self.request.user)
                today = date.today()
                my_unit_ids = Lease.objects.filter(
                    tenant=tenant,
                    status='ACTIVE',
                    start_date__lte=today,
                    end_date__gte=today
                ).values_list('unit_id', flat=True)
                
                for unit in context['units']:
                    unit.is_my_unit = unit.id in my_unit_ids
            except Tenant.DoesNotExist:
                pass
        
        return context


class UnitCreateView(LoginRequiredMixin, ManagerRequiredMixin, CreateView):
    model = Unit
    form_class = UnitForm
    template_name = 'pm/form.html'
    success_url = reverse_lazy('unit_list')


class UnitUpdateView(LoginRequiredMixin, ManagerRequiredMixin, UpdateView):
    model = Unit
    form_class = UnitForm
    template_name = 'pm/form.html'
    success_url = reverse_lazy('unit_list')


class UnitDeleteView(LoginRequiredMixin, ManagerRequiredMixin, DeleteView):
    model = Unit
    template_name = 'pm/confirm_delete.html'
    success_url = reverse_lazy('unit_list')


class TenantListView(LoginRequiredMixin, ListView):
    model = Tenant
    template_name = 'pm/tenant_list.html'
    context_object_name = 'tenants'


class TenantCreateView(LoginRequiredMixin, ManagerRequiredMixin, CreateView):
    model = Tenant
    form_class = TenantForm
    template_name = 'pm/tenant_form.html'
    success_url = reverse_lazy('tenant_list')

    def form_valid(self, form):
        response = super().form_valid(form)
        unit = form.cleaned_data.get('unit')
        if unit:
            Lease.objects.create(
                unit=unit,
                tenant=self.object,
                start_date=form.cleaned_data['start_date'],
                end_date=form.cleaned_data['end_date'],
                monthly_rent=form.cleaned_data['monthly_rent']
            )
            messages.success(self.request, f'Tenant created and assigned to {unit.property.name} - {unit.unit_number}')
        else:
            messages.success(self.request, 'Tenant created successfully')
        return response


class TenantUpdateView(LoginRequiredMixin, ManagerRequiredMixin, UpdateView):
    model = Tenant
    fields = ['user', 'first_name', 'last_name', 'email', 'phone', 'id_proof']
    template_name = 'pm/tenant_form.html'
    success_url = reverse_lazy('tenant_list')


class TenantDeleteView(LoginRequiredMixin, ManagerRequiredMixin, DeleteView):
    model = Tenant
    template_name = 'pm/tenant_confirm_delete.html'
    success_url = reverse_lazy('tenant_list')


@login_required
def my_profile(request):
    try:
        tenant = Tenant.objects.get(user=request.user)
    except Tenant.DoesNotExist:
        tenant = None
    return render(request, 'pm/my_profile.html', {'tenant': tenant})


@login_required
def my_profile_edit(request):
    try:
        tenant = Tenant.objects.get(user=request.user)
    except Tenant.DoesNotExist:
        return redirect('my_profile')
    
    if request.method == 'POST':
        form = TenantSelfForm(request.POST, request.FILES, instance=tenant)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully')
            return redirect('my_profile')
    else:
        form = TenantSelfForm(instance=tenant)
    return render(request, 'pm/my_profile_edit.html', {'form': form})


class LeaseListView(LoginRequiredMixin, ManagerRequiredMixin, ListView):
    model = Lease
    template_name = 'pm/lease_list.html'
    context_object_name = 'leases'

    def get_queryset(self):
        return Lease.objects.select_related('unit__property', 'tenant').all()


class LeaseCreateView(LoginRequiredMixin, ManagerRequiredMixin, CreateView):
    model = Lease
    form_class = LeaseForm
    template_name = 'pm/lease_form.html'
    success_url = reverse_lazy('lease_list')


@login_required
def lease_end(request, pk):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return redirect('dashboard')
    
    lease = get_object_or_404(Lease, pk=pk)
    lease.status = 'EXPIRED'
    lease.save()
    return redirect('lease_list')


class MyLeaseListView(LoginRequiredMixin, ListView):
    model = Lease
    template_name = 'pm/my_leases.html'
    context_object_name = 'leases'

    def get_queryset(self):
        return Lease.objects.filter(tenant__user=self.request.user).select_related('unit__property', 'tenant')


class PaymentListView(LoginRequiredMixin, ManagerRequiredMixin, ListView):
    model = Payment
    template_name = 'pm/payment_list.html'
    context_object_name = 'payments'
    paginate_by = 50

    def get_queryset(self):
        qs = Payment.objects.select_related('lease__tenant', 'lease__unit__property').all()
        
        tenant_id = self.request.GET.get('tenant')
        lease_id = self.request.GET.get('lease')
        month = self.request.GET.get('month')  # YYYY-MM format
        
        if tenant_id:
            qs = qs.filter(lease__tenant_id=tenant_id)
        if lease_id:
            qs = qs.filter(lease_id=lease_id)
        if month:
            try:
                year, mon = map(int, month.split('-'))
                first_day, last_day = month_range(date(year, mon, 1))
                qs = qs.filter(date__gte=first_day, date__lte=last_day)
            except (ValueError, IndexError):
                pass
        
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tenants'] = Tenant.objects.all()
        context['leases'] = Lease.objects.select_related('tenant', 'unit').all()
        return context


class PaymentCreateView(LoginRequiredMixin, ManagerRequiredMixin, CreateView):
    model = Payment
    form_class = PaymentForm
    template_name = 'pm/payment_form.html'
    success_url = reverse_lazy('payment_list')

    def get_initial(self):
        initial = super().get_initial()
        lease_id = self.request.GET.get('lease')
        if lease_id:
            initial['lease'] = lease_id
            initial['date'] = date.today()
        return initial

    def form_valid(self, form):
        messages.success(self.request, 'Payment recorded successfully')
        return super().form_valid(form)


@login_required
def payments_export_csv(request):
    is_manager = request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()
    if not is_manager:
        return HttpResponseForbidden('Forbidden')
    
    qs = Payment.objects.select_related('lease__tenant', 'lease__unit__property').all()
    
    tenant_id = request.GET.get('tenant')
    lease_id = request.GET.get('lease')
    month = request.GET.get('month')
    
    if tenant_id:
        qs = qs.filter(lease__tenant_id=tenant_id)
    if lease_id:
        qs = qs.filter(lease_id=lease_id)
    if month:
        try:
            year, mon = map(int, month.split('-'))
            first_day, last_day = month_range(date(year, mon, 1))
            qs = qs.filter(date__gte=first_day, date__lte=last_day)
        except (ValueError, IndexError):
            pass
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="payments.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['date', 'tenant', 'property', 'unit', 'lease_id', 'amount', 'method', 'reference'])
    
    for payment in qs:
        writer.writerow([
            sanitize_csv_value(payment.date),
            sanitize_csv_value(str(payment.lease.tenant)),
            sanitize_csv_value(payment.lease.unit.property.name),
            sanitize_csv_value(payment.lease.unit.unit_number),
            sanitize_csv_value(payment.lease.id),
            sanitize_csv_value(payment.amount),
            sanitize_csv_value(payment.method),
            sanitize_csv_value(payment.reference),
        ])
    
    return response


class MyPaymentsListView(LoginRequiredMixin, ListView):
    model = Payment
    template_name = 'pm/my_payments.html'
    context_object_name = 'payments'
    paginate_by = 50

    def get_queryset(self):
        return Payment.objects.filter(lease__tenant__user=self.request.user).select_related('lease__unit__property', 'lease__tenant')


@login_required
def lease_statement(request, pk):
    lease = get_object_or_404(Lease.objects.select_related('unit__property', 'tenant'), pk=pk)
    
    # Check access: manager or tenant owner
    is_manager = request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()
    is_owner = lease.tenant.user == request.user if lease.tenant.user else False
    
    if not (is_manager or is_owner):
        return redirect('dashboard')
    
    # Generate last 12 months (current month inclusive)
    today = date.today()
    months_data = []
    
    for i in range(11, -1, -1):
        # Calculate month date
        month_date = date(today.year, today.month, 1)
        if i > 0:
            # Go back i months
            month = today.month - i
            year = today.year
            while month < 1:
                month += 12
                year -= 1
            month_date = date(year, month, 1)
        
        first_day, last_day = month_range(month_date)
        
        # Only show months within lease period
        if first_day > lease.end_date or last_day < lease.start_date:
            continue
        
        # Calculate rent, paid, outstanding
        rent = lease.monthly_rent
        paid = month_total(lease, month_date)
        outstanding = max(rent - paid, Decimal('0.00'))
        
        months_data.append({
            'month': month_date.strftime('%B %Y'),
            'rent': rent,
            'paid': paid,
            'outstanding': outstanding,
        })
    
    return render(request, 'pm/lease_statement.html', {
        'lease': lease,
        'months_data': months_data,
    })


class TicketListViewManager(LoginRequiredMixin, ManagerRequiredMixin, ListView):
    model = MaintenanceTicket
    template_name = 'pm/ticket_list_manager.html'
    context_object_name = 'tickets'
    paginate_by = 50

    def get_queryset(self):
        qs = MaintenanceTicket.objects.select_related('unit__property', 'created_by', 'assigned_to').all()
        
        status = self.request.GET.get('status')
        property_id = self.request.GET.get('property')
        assigned_to = self.request.GET.get('assigned_to')
        
        if status:
            qs = qs.filter(status=status)
        if property_id:
            qs = qs.filter(unit__property_id=property_id)
        if assigned_to:
            qs = qs.filter(assigned_to_id=assigned_to)
        
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['properties'] = Property.objects.all()
        context['users'] = User.objects.filter(Q(is_staff=True) | Q(groups__name='MANAGER')).distinct()
        return context


class TicketUpdateViewManager(LoginRequiredMixin, ManagerRequiredMixin, UpdateView):
    model = MaintenanceTicket
    form_class = MaintenanceAssignForm
    template_name = 'pm/ticket_form_manager.html'
    success_url = reverse_lazy('ticket_list_manager')


class MyTicketListView(LoginRequiredMixin, ListView):
    model = MaintenanceTicket
    template_name = 'pm/my_tickets.html'
    context_object_name = 'tickets'
    paginate_by = 50

    def get_queryset(self):
        try:
            tenant = Tenant.objects.get(user=self.request.user)
            return MaintenanceTicket.objects.filter(created_by=tenant).select_related('unit__property', 'assigned_to')
        except Tenant.DoesNotExist:
            return MaintenanceTicket.objects.none()


class TicketCreateViewTenant(LoginRequiredMixin, CreateView):
    model = MaintenanceTicket
    form_class = MaintenanceTicketForm
    template_name = 'pm/ticket_form_tenant.html'
    success_url = reverse_lazy('my_tickets')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        try:
            tenant = Tenant.objects.get(user=self.request.user)
            kwargs['tenant'] = tenant
        except Tenant.DoesNotExist:
            kwargs['tenant'] = None
        return kwargs

    def form_valid(self, form):
        try:
            tenant = Tenant.objects.get(user=self.request.user)
            form.instance.created_by = tenant
        except Tenant.DoesNotExist:
            return HttpResponseForbidden('You must be a tenant to create tickets.')
        return super().form_valid(form)


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'pm/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        is_manager = self.request.user.is_staff or self.request.user.groups.filter(name='MANAGER').exists()
        context['is_manager'] = is_manager
        
        if is_manager:
            context['total_properties'] = Property.objects.count()
            context['total_units'] = Unit.objects.count()
            context['active_leases'] = Lease.objects.filter(status='ACTIVE').count()
            
            active_lease = Lease.objects.filter(
                unit=OuterRef('pk'),
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
            context['vacant_units'] = Unit.objects.filter(~Exists(active_lease)).count()
            
            context['recent_payments'] = Payment.objects.select_related(
                'lease__tenant', 'lease__unit__property'
            ).order_by('-date', '-id')[:5]
            
            context['open_tickets'] = MaintenanceTicket.objects.filter(
                status__in=['PENDING', 'IN_PROGRESS']
            ).select_related('unit__property', 'assigned_to').order_by('-created_at')[:5]
        
        return context


@login_required
def chart_collections(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    # Last 6 months
    today = date.today()
    six_months_ago = today - timedelta(days=180)
    
    payments = Payment.objects.filter(
        date__gte=six_months_ago
    ).annotate(
        month=TruncMonth('date')
    ).values('month').annotate(
        total=Sum('amount')
    ).order_by('month')
    
    months = [p['month'].strftime('%b %Y') for p in payments]
    totals = [float(p['total']) for p in payments]
    
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(months, totals)
    ax.set_xlabel('Month')
    ax.set_ylabel('Amount')
    ax.set_title('Monthly Collections (Last 6 Months)')
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig)
    
    return HttpResponse(buf.getvalue(), content_type='image/png')


@login_required
def chart_tickets(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    tickets = MaintenanceTicket.objects.filter(
        status__in=['PENDING', 'IN_PROGRESS']
    ).values('priority').annotate(
        count=Count('id')
    ).order_by('priority')
    
    priority_order = {'LOW': 0, 'MEDIUM': 1, 'HIGH': 2}
    tickets_sorted = sorted(tickets, key=lambda x: priority_order.get(x['priority'], 999))
    
    priorities = [t['priority'] for t in tickets_sorted]
    counts = [t['count'] for t in tickets_sorted]
    
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.bar(priorities, counts)
    ax.set_xlabel('Priority')
    ax.set_ylabel('Count')
    ax.set_title('Open Tickets by Priority')
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig)
    
    return HttpResponse(buf.getvalue(), content_type='image/png')


class ReportsHomeView(LoginRequiredMixin, ManagerRequiredMixin, TemplateView):
    template_name = 'pm/reports_home.html'


class RentRollView(LoginRequiredMixin, ManagerRequiredMixin, TemplateView):
    template_name = 'pm/reports_rent_roll.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        month_str = self.request.GET.get('month', date.today().strftime('%Y-%m'))
        
        try:
            year, mon = map(int, month_str.split('-'))
            month_date = date(year, mon, 1)
        except (ValueError, IndexError):
            month_date = date.today().replace(day=1)
        
        first_day, last_day = month_range(month_date)
        
        leases = Lease.objects.filter(
            status='ACTIVE',
            start_date__lte=last_day,
            end_date__gte=first_day
        ).select_related('unit__property', 'tenant')
        
        rows = []
        total_rent = Decimal('0')
        total_paid = Decimal('0')
        total_outstanding = Decimal('0')
        
        for lease in leases[:10]:
            paid = month_total(lease, month_date)
            outstanding = max(lease.monthly_rent - paid, Decimal('0'))
            rows.append({
                'property': lease.unit.property.name,
                'unit': lease.unit.unit_number,
                'tenant': str(lease.tenant),
                'monthly_rent': lease.monthly_rent,
                'paid': paid,
                'outstanding': outstanding,
            })
            total_rent += lease.monthly_rent
            total_paid += paid
            total_outstanding += outstanding
        
        context['rows'] = rows
        context['total_rent'] = total_rent
        context['total_paid'] = total_paid
        context['total_outstanding'] = total_outstanding
        context['month'] = month_date.strftime('%Y-%m')
        return context


class AgingView(LoginRequiredMixin, ManagerRequiredMixin, TemplateView):
    template_name = 'pm/reports_aging.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        leases = Lease.objects.filter(
            status='ACTIVE'
        ).select_related('unit__property', 'tenant').annotate(
            payments_sum=Sum('payments__amount', filter=Q(payments__date__lte=today))
        )
        
        rows = []
        for lease in leases[:10]:
            start = lease.start_date
            end = min(lease.end_date, today)
            
            months_elapsed = (end.year - start.year) * 12 + end.month - start.month + 1
            total_due = Decimal(months_elapsed) * lease.monthly_rent
            total_paid = lease.payments_sum or Decimal('0')
            outstanding = max(total_due - total_paid, Decimal('0'))
            
            if outstanding > 0:
                last_due_month = date(end.year, end.month, 1)
                last_due_date = date(last_due_month.year, last_due_month.month, calendar.monthrange(last_due_month.year, last_due_month.month)[1])
                days_overdue = (today - last_due_date).days
            else:
                days_overdue = 0
            
            if days_overdue <= 30:
                bucket = '0-30'
            elif days_overdue <= 60:
                bucket = '31-60'
            elif days_overdue <= 90:
                bucket = '61-90'
            else:
                bucket = '90+'
            
            rows.append({
                'tenant': str(lease.tenant),
                'property': lease.unit.property.name,
                'unit': lease.unit.unit_number,
                'monthly_rent': lease.monthly_rent,
                'total_due': total_due,
                'total_paid': total_paid,
                'outstanding': outstanding,
                'bucket': bucket,
            })
        
        context['rows'] = rows
        return context


class OccupancyView(LoginRequiredMixin, ManagerRequiredMixin, TemplateView):
    template_name = 'pm/reports_occupancy.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = date.today()
        
        properties = Property.objects.all()
        rows = []
        total_units = 0
        total_occupied = 0
        
        for prop in properties:
            units = Unit.objects.filter(property=prop)
            total = units.count()
            
            active_lease = Lease.objects.filter(
                unit=OuterRef('pk'),
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
            occupied = units.filter(Exists(active_lease)).count()
            vacant = total - occupied
            occupancy_pct = round(occupied / total * 100, 2) if total > 0 else 0
            
            rows.append({
                'property': prop.name,
                'total_units': total,
                'occupied_units': occupied,
                'vacant_units': vacant,
                'occupancy_pct': occupancy_pct,
            })
            total_units += total
            total_occupied += occupied
        
        total_vacant = total_units - total_occupied
        total_occupancy_pct = round(total_occupied / total_units * 100, 2) if total_units > 0 else 0
        
        context['rows'] = rows
        context['total_units'] = total_units
        context['total_occupied'] = total_occupied
        context['total_vacant'] = total_vacant
        context['total_occupancy_pct'] = total_occupancy_pct
        return context


@login_required
def reports_rent_roll_csv(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    month_str = request.GET.get('month', date.today().strftime('%Y-%m'))
    try:
        year, mon = map(int, month_str.split('-'))
        month_date = date(year, mon, 1)
    except (ValueError, IndexError):
        month_date = date.today().replace(day=1)
    
    first_day, last_day = month_range(month_date)
    
    leases = Lease.objects.filter(
        status='ACTIVE',
        start_date__lte=last_day,
        end_date__gte=first_day
    ).select_related('unit__property', 'tenant')
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="rent_roll_{month_str}.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['property', 'unit', 'tenant', 'monthly_rent', 'paid_this_month', 'outstanding'])
    
    for lease in leases:
        paid = month_total(lease, month_date)
        outstanding = max(lease.monthly_rent - paid, Decimal('0'))
        writer.writerow([
            sanitize_csv_value(lease.unit.property.name),
            sanitize_csv_value(lease.unit.unit_number),
            sanitize_csv_value(str(lease.tenant)),
            sanitize_csv_value(lease.monthly_rent),
            sanitize_csv_value(paid),
            sanitize_csv_value(outstanding),
        ])
    
    return response


@login_required
def reports_aging_csv(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    today = date.today()
    leases = Lease.objects.filter(
        status='ACTIVE'
    ).select_related('unit__property', 'tenant').annotate(
        payments_sum=Sum('payments__amount', filter=Q(payments__date__lte=today))
    )
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="aging.csv"'
    
    writer = csv.writer(response)
    writer.writerow(['tenant', 'property', 'unit', 'monthly_rent', 'total_due', 'total_paid', 'outstanding', 'bucket'])
    
    for lease in leases:
        start = lease.start_date
        end = min(lease.end_date, today)
        
        months_elapsed = (end.year - start.year) * 12 + end.month - start.month + 1
        total_due = Decimal(months_elapsed) * lease.monthly_rent
        total_paid = lease.payments_sum or Decimal('0')
        outstanding = max(total_due - total_paid, Decimal('0'))
        
        if outstanding > 0:
            last_due_month = date(end.year, end.month, 1)
            last_due_date = date(last_due_month.year, last_due_month.month, calendar.monthrange(last_due_month.year, last_due_month.month)[1])
            days_overdue = (today - last_due_date).days
        else:
            days_overdue = 0
        
        if days_overdue <= 30:
            bucket = '0-30'
        elif days_overdue <= 60:
            bucket = '31-60'
        elif days_overdue <= 90:
            bucket = '61-90'
        else:
            bucket = '90+'
        
        writer.writerow([
            sanitize_csv_value(str(lease.tenant)),
            sanitize_csv_value(lease.unit.property.name),
            sanitize_csv_value(lease.unit.unit_number),
            sanitize_csv_value(lease.monthly_rent),
            sanitize_csv_value(total_due),
            sanitize_csv_value(total_paid),
            sanitize_csv_value(outstanding),
            sanitize_csv_value(bucket),
        ])
    
    return response


@login_required
def reports_chart_occupancy(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    today = date.today()
    properties = Property.objects.all()
    
    prop_names = []
    occupancy_pcts = []
    
    for prop in properties:
        units = Unit.objects.filter(property=prop)
        total = units.count()
        
        if total > 0:
            active_lease = Lease.objects.filter(
                unit=OuterRef('pk'),
                status='ACTIVE',
                start_date__lte=today,
                end_date__gte=today
            )
            occupied = units.filter(Exists(active_lease)).count()
            occupancy_pct = round(occupied / total * 100, 2)
            
            prop_names.append(prop.name)
            occupancy_pcts.append(occupancy_pct)
    
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar(prop_names, occupancy_pcts)
    ax.set_xlabel('Property')
    ax.set_ylabel('Occupancy %')
    ax.set_title('Occupancy by Property')
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig)
    
    return HttpResponse(buf.getvalue(), content_type='image/png')


@login_required
def reports_chart_aging(request):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return HttpResponseForbidden('Forbidden')
    
    today = date.today()
    leases = Lease.objects.filter(
        status='ACTIVE'
    ).annotate(
        payments_sum=Sum('payments__amount', filter=Q(payments__date__lte=today))
    )
    
    buckets = {'0-30': 0, '31-60': 0, '61-90': 0, '90+': 0}
    
    for lease in leases:
        start = lease.start_date
        end = min(lease.end_date, today)
        
        months_elapsed = (end.year - start.year) * 12 + end.month - start.month + 1
        total_due = Decimal(months_elapsed) * lease.monthly_rent
        total_paid = lease.payments_sum or Decimal('0')
        outstanding = max(total_due - total_paid, Decimal('0'))
        
        if outstanding > 0:
            last_due_month = date(end.year, end.month, 1)
            last_due_date = date(last_due_month.year, last_due_month.month, calendar.monthrange(last_due_month.year, last_due_month.month)[1])
            days_overdue = (today - last_due_date).days
            
            if days_overdue <= 30:
                buckets['0-30'] += 1
            elif days_overdue <= 60:
                buckets['31-60'] += 1
            elif days_overdue <= 90:
                buckets['61-90'] += 1
            else:
                buckets['90+'] += 1
    
    bucket_names = list(buckets.keys())
    counts = list(buckets.values())
    
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.bar(bucket_names, counts)
    ax.set_xlabel('Days Overdue')
    ax.set_ylabel('Count')
    ax.set_title('Aging Buckets')
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close(fig)
    
    return HttpResponse(buf.getvalue(), content_type='image/png')


@login_required
def request_to_rent(request, unit_id):
    unit = get_object_or_404(Unit, pk=unit_id)
    RentalRequest.objects.create(unit=unit, user=request.user)
    messages.success(request, f'Your rental request for {unit.property.name} - {unit.unit_number} has been submitted. The manager will contact you soon.')
    return redirect('property_detail', pk=unit.property.pk)


class RentalRequestListView(LoginRequiredMixin, ManagerRequiredMixin, ListView):
    model = RentalRequest
    template_name = 'pm/rental_request_list.html'
    context_object_name = 'requests'
    paginate_by = 25

    def get_queryset(self):
        return RentalRequest.objects.filter(status='PENDING').select_related('unit__property', 'user').order_by('-created_at')


@login_required
def rental_request_approve(request, pk):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return redirect('dashboard')
    
    rental_request = get_object_or_404(RentalRequest, pk=pk)
    
    if request.method == 'POST':
        from datetime import datetime
        from decimal import Decimal
        
        try:
            start_date = datetime.strptime(request.POST.get('start_date'), '%Y-%m-%d').date()
            end_date = datetime.strptime(request.POST.get('end_date'), '%Y-%m-%d').date()
            monthly_rent = Decimal(request.POST.get('monthly_rent', rental_request.unit.rent_amount))
            
            # Validate dates
            if end_date <= start_date:
                messages.error(request, 'End date must be after start date')
                return render(request, 'pm/rental_request_approve.html', {
                    'rental_request': rental_request,
                    'suggested_rent': rental_request.unit.rent_amount
                })
            
            # Check for overlapping leases
            overlapping = Lease.objects.filter(unit=rental_request.unit)
            for other in overlapping:
                # Allow edge-touching
                if end_date == other.start_date or start_date == other.end_date:
                    continue
                # Check for overlap
                if not (end_date <= other.start_date or start_date >= other.end_date):
                    messages.error(request, f'This unit already has a lease from {other.start_date} to {other.end_date}. Cannot create overlapping lease.')
                    return render(request, 'pm/rental_request_approve.html', {
                        'rental_request': rental_request,
                        'suggested_rent': rental_request.unit.rent_amount
                    })
            
            # Get or create tenant profile
            tenant, created = Tenant.objects.get_or_create(
                user=rental_request.user,
                defaults={
                    'first_name': rental_request.user.first_name or rental_request.user.username,
                    'last_name': rental_request.user.last_name or '',
                    'email': rental_request.user.email or f'{rental_request.user.username}@example.com',
                }
            )
            
            # Create lease
            Lease.objects.create(
                unit=rental_request.unit,
                tenant=tenant,
                start_date=start_date,
                end_date=end_date,
                monthly_rent=monthly_rent
            )
            
            rental_request.status = 'APPROVED'
            rental_request.save()
            
            messages.success(request, f'Rental request approved and lease created for {rental_request.user.username}')
            return redirect('rental_request_list')
        except Exception as e:
            messages.error(request, f'Error creating lease: {str(e)}')
    
    return render(request, 'pm/rental_request_approve.html', {
        'rental_request': rental_request,
        'suggested_rent': rental_request.unit.rent_amount
    })


@login_required
def rental_request_reject(request, pk):
    if not (request.user.is_staff or request.user.groups.filter(name='MANAGER').exists()):
        return redirect('dashboard')
    
    rental_request = get_object_or_404(RentalRequest, pk=pk)
    rental_request.status = 'REJECTED'
    rental_request.save()
    messages.info(request, f'Rental request rejected for {rental_request.user.username}')
    return redirect('rental_request_list')


class RenewalListView(LoginRequiredMixin, ManagerRequiredMixin, ListView):
    model = Lease
    template_name = 'pm/lease_expiring_list.html'
    context_object_name = 'leases'
    paginate_by = 25

    def get_queryset(self):
        today = date.today()
        thirty_days = today + timedelta(days=30)
        return Lease.objects.filter(
            end_date__gte=today,
            end_date__lte=thirty_days
        ).select_related('unit__property', 'tenant').order_by('end_date', 'id')


class LeaseRenewView(LoginRequiredMixin, ManagerRequiredMixin, TemplateView):
    template_name = 'pm/lease_renew.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        lease = get_object_or_404(Lease, pk=self.kwargs['pk'])
        context['lease'] = lease
        context['form'] = LeaseRenewForm(old_lease=lease)
        return context

    def post(self, request, *args, **kwargs):
        lease = get_object_or_404(Lease, pk=self.kwargs['pk'])
        form = LeaseRenewForm(request.POST, old_lease=lease)
        
        if form.is_valid():
            new_lease = Lease.objects.create(
                unit=lease.unit,
                tenant=lease.tenant,
                start_date=form.cleaned_data['new_start_date'],
                end_date=form.cleaned_data['new_end_date'],
                monthly_rent=form.cleaned_data['new_monthly_rent']
            )
            messages.success(request, f'Lease renewed successfully for {lease.tenant}.')
            return redirect('lease_expiring_list')
        
        context = self.get_context_data(**kwargs)
        context['form'] = form
        return self.render_to_response(context)
