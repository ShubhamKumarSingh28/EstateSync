import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pm.models import Payment, Lease
from datetime import date
from django.core.exceptions import ValidationError

l = Lease.objects.first()
p = Payment(lease=l, amount=0, date=date.today(), method='CASH')
result = 'OK'
try:
    p.save()
    result = 'ZERO_ALLOWED'
except ValidationError:
    result = 'ZERO_BLOCKED'
print(result)
