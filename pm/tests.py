from django.test import TestCase, Client
from django.contrib.auth.models import User, Group
from django.db import IntegrityError
from django.core.exceptions import ValidationError
from datetime import date, timedelta
from decimal import Decimal
from pm.models import Property, Unit, Tenant, Lease, MaintenanceTicket


class TenantOneToOneTest(TestCase):
    def test_duplicate_user_raises_integrity_error(self):
        user = User.objects.create_user(username='testuser', password='pass')
        Tenant.objects.create(user=user, first_name='First', email='first@test.com')
        
        with self.assertRaises(IntegrityError):
            Tenant.objects.create(user=user, first_name='Second', email='second@test.com')


class CSVExportPermissionTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.tenant_user = User.objects.create_user(username='tenant', password='pass')
        self.manager_user = User.objects.create_user(username='manager', password='pass')
        manager_group, _ = Group.objects.get_or_create(name='MANAGER')
        self.manager_user.groups.add(manager_group)
    
    def test_tenant_csv_export_returns_403(self):
        self.client.login(username='tenant', password='pass')
        response = self.client.get('/pm/payments/export/')
        self.assertEqual(response.status_code, 403)
    
    def test_manager_csv_export_returns_200(self):
        self.client.login(username='manager', password='pass')
        response = self.client.get('/pm/payments/export/')
        self.assertEqual(response.status_code, 200)


class TicketUnitSpoofTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='tenant', password='pass')
        self.tenant = Tenant.objects.create(user=self.user, first_name='Test', email='test@test.com')
        
        self.property = Property.objects.create(name='TestProp', type='APARTMENT')
        self.allowed_unit = Unit.objects.create(property=self.property, unit_number='A-1', rent_amount=1000)
        self.forbidden_unit = Unit.objects.create(property=self.property, unit_number='B-1', rent_amount=1000)
        
        Lease.objects.create(
            unit=self.allowed_unit,
            tenant=self.tenant,
            start_date=date.today() - timedelta(days=1),
            end_date=date.today() + timedelta(days=30),
            monthly_rent=Decimal('1000.00'),
            status='ACTIVE'
        )
    
    def test_tenant_cannot_spoof_unauthorized_unit(self):
        self.client.login(username='tenant', password='pass')
        before_count = MaintenanceTicket.objects.count()
        
        response = self.client.post('/pm/my/tickets/create/', {
            'unit': self.forbidden_unit.id,
            'title': 'Spoof',
            'description': 'Test',
            'priority': 'LOW'
        })
        
        after_count = MaintenanceTicket.objects.count()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(before_count, after_count)
        self.assertIn('errorlist', response.content.decode())


class OpenTicketUniqConstraintTest(TestCase):
    def setUp(self):
        self.property = Property.objects.create(name='TestProp', type='APARTMENT')
        self.unit = Unit.objects.create(property=self.property, unit_number='A-1', rent_amount=1000)
        self.tenant = Tenant.objects.create(first_name='Test', email='test@test.com')
    
    def test_duplicate_pending_ticket_raises_integrity_error(self):
        MaintenanceTicket.objects.create(
            unit=self.unit,
            created_by=self.tenant,
            title='Leaky Faucet',
            description='Test',
            status='PENDING'
        )
        
        with self.assertRaises(ValidationError):
            MaintenanceTicket.objects.create(
                unit=self.unit,
                created_by=self.tenant,
                title='Leaky Faucet',
                description='Another',
                status='PENDING'
            )
    
    def test_duplicate_in_progress_ticket_raises_integrity_error(self):
        MaintenanceTicket.objects.create(
            unit=self.unit,
            created_by=self.tenant,
            title='Broken Door',
            description='Test',
            status='IN_PROGRESS'
        )
        
        with self.assertRaises(ValidationError):
            MaintenanceTicket.objects.create(
                unit=self.unit,
                created_by=self.tenant,
                title='Broken Door',
                description='Another',
                status='PENDING'
            )
    
    def test_duplicate_allowed_when_first_completed(self):
        ticket1 = MaintenanceTicket.objects.create(
            unit=self.unit,
            created_by=self.tenant,
            title='Fixed Issue',
            description='Test',
            status='COMPLETED'
        )
        
        ticket2 = MaintenanceTicket.objects.create(
            unit=self.unit,
            created_by=self.tenant,
            title='Fixed Issue',
            description='Another',
            status='PENDING'
        )
        
        self.assertIsNotNone(ticket2.id)
    
    def test_case_insensitive_title_constraint(self):
        MaintenanceTicket.objects.create(
            unit=self.unit,
            created_by=self.tenant,
            title='Leaky Faucet',
            description='Test',
            status='PENDING'
        )
        
        with self.assertRaises(ValidationError):
            MaintenanceTicket.objects.create(
                unit=self.unit,
                created_by=self.tenant,
                title='LEAKY FAUCET',
                description='Another',
                status='PENDING'
            )
