# Production Deployment Guide

## Overview

This document covers production hardening and deployment configuration for the Property Management System.

## Settings Configuration

### Development (Default)
```bash
python manage.py runserver
```
Uses `config.settings.base` with DEBUG=True

### Production
```bash
python manage.py runserver --settings=config.settings.deploy
```
Uses `config.settings.deploy` with production hardening:
- DEBUG = False
- ALLOWED_HOSTS = ['*'] (MUST be restricted to actual domains)
- CSRF_COOKIE_SECURE = True
- SESSION_COOKIE_SECURE = True
- CSRF_COOKIE_HTTPONLY = True
- SESSION_COOKIE_HTTPONLY = True
- SECURE_PROXY_SSL_HEADER configured for reverse proxy
- Logging to logs/app.log (rotating, 5MB max, 5 backups)

## Pre-Deployment Checklist

Run the deployment check command:
```bash
python manage.py check_deploy --settings=config.settings.deploy
```

This validates:
- DEBUG/ALLOWED_HOSTS/cookie security flags
- Error templates (403.html, 404.html, 500.html)
- Logs directory writability
- Django system checks

## Required Configuration Changes

### 1. ALLOWED_HOSTS
Edit `config/settings/deploy.py`:
```python
ALLOWED_HOSTS = ['yourdomain.com', 'www.yourdomain.com']
```

### 2. CSRF_TRUSTED_ORIGINS
For cross-origin requests:
```python
CSRF_TRUSTED_ORIGINS = ['https://yourdomain.com']
```

### 3. SECRET_KEY
Generate a new secret key:
```python
from django.core.management.utils import get_random_secret_key
print(get_random_secret_key())
```
Update in `config/settings/base.py` or use environment variable.

### 4. Email Configuration
Uncomment and configure SMTP in `config/settings/deploy.py`:
```python
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.example.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'your-email@example.com'
EMAIL_HOST_PASSWORD = 'your-password'
```

### 5. Database
For production, use PostgreSQL or MySQL instead of SQLite:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'pm_db',
        'USER': 'pm_user',
        'PASSWORD': 'secure_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

## Security Features

### CSV Injection Protection
All CSV exports use `sanitize_csv_value()` from `pm/csv_utils.py` to prevent formula injection attacks.

### Admin Safety
- Readonly fields: created_at, updated_at
- Tenant.user field locked after creation
- All admin actions respect model validation

### Access Control
- Manager-only views return 403 for tenants (not redirects)
- ManagerRequiredMixin enforces staff or MANAGER group
- Templates use has_group filter for conditional rendering

### Error Pages
Custom error templates with Bootstrap styling:
- templates/403.html (Forbidden)
- templates/404.html (Not Found)
- templates/500.html (Server Error)

## Management Commands

### Daily Cron Job
```bash
python manage.py cron_daily
```
- Updates lease statuses
- Reports expiring leases count

### Deployment Check
```bash
python manage.py check_deploy --settings=config.settings.deploy
```
- Validates production configuration
- Checks security settings
- Verifies file permissions

### Lease Status Update
```bash
python manage.py check_leases
```
- Updates ACTIVE/EXPIRED status based on dates

## Logging

Logs are written to `logs/app.log`:
- WARNING+ level messages
- Rotating file handler (5MB, 5 backups)
- Django requests and application exceptions
- Sensitive fields filtered

View logs:
```bash
tail -f logs/app.log
```

## Static Files

Collect static files for production:
```bash
python manage.py collectstatic --settings=config.settings.deploy
```

Configure web server (nginx/Apache) to serve from STATIC_ROOT.

## Database Migrations

Always run migrations before deployment:
```bash
python manage.py migrate --settings=config.settings.deploy
```

## Testing

Run all tests:
```bash
python manage.py test pm
```

Run hardening tests only:
```bash
python manage.py test pm.tests_hardening
```

## Deployment Workflow

1. Update code from repository
2. Activate virtual environment
3. Install dependencies: `pip install -r requirements.txt`
4. Run migrations: `python manage.py migrate --settings=config.settings.deploy`
5. Collect static files: `python manage.py collectstatic --noinput --settings=config.settings.deploy`
6. Run deployment check: `python manage.py check_deploy --settings=config.settings.deploy`
7. Restart application server (gunicorn/uwsgi)
8. Run daily cron: `python manage.py cron_daily --settings=config.settings.deploy`

## Recommended Production Stack

- **Web Server**: nginx (reverse proxy, static files)
- **App Server**: gunicorn or uwsgi
- **Database**: PostgreSQL 12+
- **Cache**: Redis (for sessions/cache)
- **Process Manager**: systemd or supervisor
- **SSL**: Let's Encrypt (certbot)

## Environment Variables (Recommended)

Instead of hardcoding secrets, use environment variables:
```python
import os
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY')
DEBUG = os.environ.get('DJANGO_DEBUG', 'False') == 'True'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',')
```

## Monitoring

- Set up error email notifications (ADMINS setting)
- Monitor logs/app.log for warnings/errors
- Set up uptime monitoring (e.g., UptimeRobot)
- Configure application performance monitoring (e.g., Sentry)

## Backup Strategy

1. Database: Daily automated backups
2. Media files: Sync to S3 or backup storage
3. Logs: Archive and rotate regularly
4. Test restore procedures monthly

## Support

For issues or questions, refer to Django documentation:
- https://docs.djangoproject.com/en/stable/howto/deployment/
- https://docs.djangoproject.com/en/stable/howto/deployment/checklist/
