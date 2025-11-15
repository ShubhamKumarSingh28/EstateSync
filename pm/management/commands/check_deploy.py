from django.core.management.base import BaseCommand
from django.conf import settings
from django.core.management import call_command
from pathlib import Path
import sys


class Command(BaseCommand):
    help = 'Check deployment readiness and configuration'

    def handle(self, *args, **options):
        issues = []
        
        self.stdout.write('=== Deployment Configuration Check ===\n')
        
        # Check DEBUG
        self.stdout.write(f'DEBUG: {settings.DEBUG}')
        if settings.DEBUG:
            issues.append('DEBUG is True - should be False in production')
        
        # Check ALLOWED_HOSTS
        self.stdout.write(f'ALLOWED_HOSTS: {settings.ALLOWED_HOSTS}')
        if '*' in settings.ALLOWED_HOSTS:
            issues.append('ALLOWED_HOSTS contains "*" - restrict to actual domains')
        
        # Check cookie flags
        csrf_secure = getattr(settings, 'CSRF_COOKIE_SECURE', False)
        session_secure = getattr(settings, 'SESSION_COOKIE_SECURE', False)
        csrf_httponly = getattr(settings, 'CSRF_COOKIE_HTTPONLY', False)
        session_httponly = getattr(settings, 'SESSION_COOKIE_HTTPONLY', False)
        
        self.stdout.write(f'CSRF_COOKIE_SECURE: {csrf_secure}')
        self.stdout.write(f'SESSION_COOKIE_SECURE: {session_secure}')
        self.stdout.write(f'CSRF_COOKIE_HTTPONLY: {csrf_httponly}')
        self.stdout.write(f'SESSION_COOKIE_HTTPONLY: {session_httponly}')
        
        if not csrf_secure:
            issues.append('CSRF_COOKIE_SECURE is False')
        if not session_secure:
            issues.append('SESSION_COOKIE_SECURE is False')
        if not csrf_httponly:
            issues.append('CSRF_COOKIE_HTTPONLY is False')
        if not session_httponly:
            issues.append('SESSION_COOKIE_HTTPONLY is False')
        
        # Check error templates
        self.stdout.write('\nError Templates:')
        base_dir = Path(settings.BASE_DIR)
        templates_dir = base_dir / 'templates'
        
        for error_page in ['403.html', '404.html', '500.html']:
            path = templates_dir / error_page
            exists = path.exists()
            status = 'OK' if exists else 'MISSING'
            self.stdout.write(f'  {error_page}: {status}')
            if not exists:
                issues.append(f'Missing error template: {error_page}')
        
        # Check logs directory
        self.stdout.write('\nLogs Directory:')
        logs_dir = base_dir / 'logs'
        if logs_dir.exists():
            self.stdout.write(f'  logs/ exists: OK')
            # Test write permission
            test_file = logs_dir / '.write_test'
            try:
                test_file.touch()
                test_file.unlink()
                self.stdout.write(f'  logs/ writable: OK')
            except Exception as e:
                self.stdout.write(f'  logs/ writable: FAILED')
                issues.append(f'logs/ not writable: {e}')
        else:
            self.stdout.write(f'  logs/ exists: MISSING')
            issues.append('logs/ directory missing')
        
        # Run Django system check
        self.stdout.write('\nRunning Django system checks...')
        try:
            call_command('check', '--deploy', stdout=sys.stdout, stderr=sys.stderr)
        except SystemExit as e:
            if e.code != 0:
                issues.append(f'Django check --deploy found issues (exit code {e.code})')
        
        # Summary
        self.stdout.write('\n=== Summary ===')
        if issues:
            self.stdout.write(self.style.ERROR(f'\n{len(issues)} issue(s) found:'))
            for issue in issues:
                self.stdout.write(self.style.ERROR(f'  - {issue}'))
            sys.exit(1)
        else:
            self.stdout.write(self.style.SUCCESS('\nAll checks passed'))
