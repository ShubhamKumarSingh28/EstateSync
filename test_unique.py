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
