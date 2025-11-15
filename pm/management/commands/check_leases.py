from django.core.management.base import BaseCommand
from pm.models import Lease


class Command(BaseCommand):
    help = 'Check and update lease statuses based on current date'

    def handle(self, *args, **options):
        leases = Lease.objects.all()
        active_count = 0
        expired_count = 0
        
        for lease in leases:
            old_status = lease.status
            lease.set_status_today()
            if old_status != lease.status:
                lease.save()
            
            if lease.status == 'ACTIVE':
                active_count += 1
            else:
                expired_count += 1
        
        self.stdout.write(self.style.SUCCESS(
            f'Lease status check complete: {active_count} active, {expired_count} expired'
        ))
