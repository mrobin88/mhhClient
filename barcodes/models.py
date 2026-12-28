"""One barcode per client, scanned at the front door to check in."""
from django.db import models

from .codes import new_code


class ClientBarcode(models.Model):
    client = models.OneToOneField('clients.Client', on_delete=models.CASCADE, related_name='barcode')
    code = models.CharField(max_length=20, unique=True, default=new_code, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Barcode {self.pk}'
