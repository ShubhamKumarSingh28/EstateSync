# Production Hardening - Quick Reference

## Commands

### Run with Production Settings
```bash
python manage.py <command> --settings=config.settings.deploy
```

### Check Deployment Readiness
```bash
python manage.py check_deploy --settings=config.settings.deploy
```

### Daily Maintenance
```bash
python manage.py cron_daily --settings=config.settings.deploy
```

### Run Tests
```bash
python manage.py test pm
python manage.py test pm.tests_hardening
```

## Key Files

| File | Purpose |
|------|---------|
| `config/settings/base.py` | Base settings (development) |
| `config/settings/deploy.py` | Production settings |
| `pm/csv_utils.py` | CSV injection protection |
| `logs/app.log` | Application logs (rotating) |
| `templates/403.html` | Forbidden error page |
| `templates/404.html` | Not Found error page |
| `templates/500.html` | Server Error error page |
| `DEPLOYMENT.md` | Full deployment guide |

## Security Features

✓ DEBUG=False in production
✓ Secure cookies (HTTPS-only)
✓ CSV injection protection
✓ Admin readonly fields
✓ Error pages (403/404/500)
✓ Rotating logs (5MB, 5 backups)
✓ Access control (403 for unauthorized)

## Before Production Deploy

1. Edit `config/settings/deploy.py`:
   - Set ALLOWED_HOSTS to actual domains
   - Configure CSRF_TRUSTED_ORIGINS
   - Set up SMTP email backend
   - Generate new SECRET_KEY

2. Run checks:
   ```bash
   python manage.py check_deploy --settings=config.settings.deploy
   python manage.py test pm
   ```

3. Migrate and collect static:
   ```bash
   python manage.py migrate --settings=config.settings.deploy
   python manage.py collectstatic --settings=config.settings.deploy
   ```

## Test Results

- **Total Tests:** 15 (8 original + 7 hardening)
- **Status:** All passing ✓
- **Coverage:** Models, views, CSV, permissions, commands

## No Breaking Changes

All changes are infrastructure-only:
- No model changes
- No URL changes
- No business logic changes
- Existing functionality preserved
