import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from pm.models import Property, Unit
from django.db import IntegrityError

p = Property.objects.first()
ok = 'OK'
try:
    Unit.objects.create(property=p, unit_number='A-101')
    ok = 'DUPLICATE NOT BLOCKED'
except IntegrityError:
    ok = 'DUPLICATE BLOCKED'
print(ok)
