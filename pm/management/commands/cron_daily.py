from django.core.management.base import BaseCommand
from django.core.management import call_command
from datetime import date, timedelta
from pm.models import Lease


class Command(BaseCommand):
    help = 'Daily cron job: update lease statuses and report expiring leases'

    def handle(self, *args, **options):
        self.stdout.write('Running daily cron tasks...')
        
        # Update lease statuses
        call_command('check_leases')
        
        # Report expiring leases
        today = date.today()
        thirty_days = today + timedelta(days=30)
        expiring = Lease.objects.filter(
            end_date__gte=today,
            end_date__lte=thirty_days
        ).count()
        
        self.stdout.write(f'Leases expiring in 30 days: {expiring}')
        self.stdout.write(self.style.SUCCESS('Daily cron completed'))
