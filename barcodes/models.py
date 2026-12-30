"""One barcode per client, scanned at the front door to check in."""
from django.db import models

from .codes import new_code


class ClientBarcode(models.Model):
    client = models.OneToOneField('clients.Client', on_delete=models.CASCADE, related_name='barcode')
    code = models.CharField(max_length=20, unique=True, default=new_code, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Barcode {self.pk}'


class ClientVisit(models.Model):
    """A day a client checked in. Only the date: why they came stays in the staff-only case note."""
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='visits')
    visit_date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['client', 'visit_date'], name='one_visit_per_client_per_day'),
        ]

    def __str__(self):
        return f'Visit {self.pk}'
