from django.test import TestCase, override_settings
from django.contrib.auth.models import User, Group
from django.core.management import call_command
from io import StringIO
from pathlib import Path
from pm.csv_utils import sanitize_csv_value


class CSVSanitizationTest(TestCase):
    def test_sanitize_formula_injection(self):
        self.assertEqual(sanitize_csv_value('=1+1'), "'=1+1")
        self.assertEqual(sanitize_csv_value('+1+1'), "'+1+1")
        self.assertEqual(sanitize_csv_value('-1+1'), "'-1+1")
        self.assertEqual(sanitize_csv_value('@SUM(A1:A10)'), "'@SUM(A1:A10)")
    
    def test_sanitize_safe_values(self):
        self.assertEqual(sanitize_csv_value('normal text'), 'normal text')
        self.assertEqual(sanitize_csv_value('123'), '123')
        self.assertEqual(sanitize_csv_value(None), '')


class ManagementCommandsTest(TestCase):
    def test_cron_daily_runs(self):
        out = StringIO()
        call_command('cron_daily', stdout=out)
        output = out.getvalue()
        self.assertIn('Daily cron completed', output)
        self.assertIn('Leases expiring in 30 days:', output)
    
    def test_check_deploy_runs(self):
        out = StringIO()
        try:
            call_command('check_deploy', stdout=out)
        except SystemExit:
            pass
        output = out.getvalue()
        self.assertIn('Deployment Configuration Check', output)
        self.assertIn('DEBUG:', output)


class ErrorPagesTest(TestCase):
    def test_error_templates_exist(self):
        from django.conf import settings
        base_dir = Path(settings.BASE_DIR)
        templates_dir = base_dir / 'templates'
        
        self.assertTrue((templates_dir / '403.html').exists())
        self.assertTrue((templates_dir / '404.html').exists())
        self.assertTrue((templates_dir / '500.html').exists())


@override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
class PermissionDeniedTest(TestCase):
    def setUp(self):
        self.manager_group, _ = Group.objects.get_or_create(name='MANAGER')
        self.tenant_group, _ = Group.objects.get_or_create(name='TENANT')
        
        self.manager = User.objects.create_user('manager', password='pass')
        self.manager.groups.add(self.manager_group)
        
        self.tenant = User.objects.create_user('tenant', password='pass')
        self.tenant.groups.add(self.tenant_group)
    
    def test_tenant_blocked_from_manager_dashboard(self):
        self.client.login(username='tenant', password='pass')
        response = self.client.get('/pm/dashboard/')
        self.assertEqual(response.status_code, 403)
    
    def test_tenant_blocked_from_reports(self):
        self.client.login(username='tenant', password='pass')
        response = self.client.get('/pm/reports/')
        self.assertEqual(response.status_code, 403)
