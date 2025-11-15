import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pm.models import Lease, Unit, Tenant
from datetime import date, timedelta
from django.core.exceptions import ValidationError

u = Unit.objects.first()
t = Tenant.objects.first()
today = date.today()

try:
    l = Lease.objects.create(
        unit=u, 
        tenant=t, 
        start_date=today + timedelta(days=10), 
        end_date=today + timedelta(days=100), 
        monthly_rent=1500
    )
    print('OVERLAP NOT BLOCKED')
except ValidationError as e:
    print('OVERLAP BLOCKED:', str(e))
