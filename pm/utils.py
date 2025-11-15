from datetime import date
from decimal import Decimal
import calendar


def month_range(d: date) -> tuple:
    """Returns (first_day, last_day) of the calendar month containing date d."""
    first_day = date(d.year, d.month, 1)
    last_day_num = calendar.monthrange(d.year, d.month)[1]
    last_day = date(d.year, d.month, last_day_num)
    return first_day, last_day


def month_total(lease, d: date) -> Decimal:
    """Sum of payments in the month containing date d for the given lease."""
    first_day, last_day = month_range(d)
    total = lease.payments.filter(date__gte=first_day, date__lte=last_day).aggregate(
        total=models.Sum('amount')
    )['total']
    return total or Decimal('0.00')


# Import models after function definitions to avoid circular import
from django.db import models
