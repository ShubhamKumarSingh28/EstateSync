import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from datetime import date, timedelta
from pm.models import Unit, Tenant, Lease
from django.core.exceptions import ValidationError

u = Unit.objects.get(unit_number='B-201')
t = Tenant.objects.first()
s = Lease(unit=u, tenant=t, start_date=date.today()+timedelta(days=15), end_date=date.today()+timedelta(days=45), monthly_rent=22000)
err = None
try:
    s.full_clean()
    s.save()
except ValidationError as e:
    err = 'OVERLAP'
print(err or 'NO_OVERLAP')
