from django.db import migrations

# The author the kiosk puts on every check-in note, copied here so this migration never changes.
KIOSK_NOTE_AUTHOR = 'Self check-in (kiosk)'


def add_past_visits(apps, schema_editor):
    """Count check-ins from before this table existed. Reads who and when, never what a note says."""
    CaseNote = apps.get_model('clients', 'CaseNote')
    ClientVisit = apps.get_model('barcodes', 'ClientVisit')
    days = (
        CaseNote.objects.filter(staff_member=KIOSK_NOTE_AUTHOR, note_date__isnull=False)
        .order_by('client_id', 'note_date').values_list('client_id', 'note_date').distinct()
    )
    ClientVisit.objects.bulk_create(
        [ClientVisit(client_id=client_id, visit_date=day) for client_id, day in days],
        batch_size=500, ignore_conflicts=True,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('barcodes', '0003_clientvisit'),
    ]

    operations = [
        migrations.RunPython(add_past_visits, migrations.RunPython.noop),
    ]
