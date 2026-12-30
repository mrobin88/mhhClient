from django.db import migrations

from barcodes.codes import new_code


def add_barcodes(apps, schema_editor):
    """Give a barcode to everyone who was already in the system."""
    Client = apps.get_model('clients', 'Client')
    ClientBarcode = apps.get_model('barcodes', 'ClientBarcode')
    # Only ids are read: loading whole clients would touch the encrypted SSN column.
    missing = Client.objects.filter(barcode__isnull=True).order_by('pk').values_list('pk', flat=True)
    ClientBarcode.objects.bulk_create(
        [ClientBarcode(client_id=pk, code=new_code()) for pk in missing], batch_size=500,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('barcodes', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(add_barcodes, migrations.RunPython.noop),
    ]
