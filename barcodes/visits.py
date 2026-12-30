"""Record the days a client checks in, and count them by month. Never reads case notes."""
from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone

from .models import ClientVisit

MONTHS_SHOWN = 6


def record_visit(client_id):
    """Checking in again on the same day is still one visit."""
    ClientVisit.objects.get_or_create(client_id=client_id, visit_date=timezone.localdate())


def visit_summary(client_id):
    """The total, and a count for each recent month (newest first, zeros included). No exact dates."""
    visits = ClientVisit.objects.filter(client_id=client_id)
    counts = dict(
        visits.annotate(month=TruncMonth('visit_date')).values('month')
        .annotate(count=Count('pk')).values_list('month', 'count')
    )
    month = timezone.localdate().replace(day=1)
    months = []
    for _ in range(MONTHS_SHOWN):
        months.append({'month': month.strftime('%Y-%m'), 'count': counts.get(month, 0)})
        month = month.replace(year=month.year - 1, month=12) if month.month == 1 else month.replace(month=month.month - 1)
    return {'total': sum(counts.values()), 'months': months}
