# A text to everyone waits until an administrator approves it.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('clients', '0059_text_campaigns_and_client_sms'),
    ]

    operations = [
        migrations.AddField(
            model_name='textcampaign',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='textcampaign',
            name='approved_by',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='approved_text_campaigns',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name='textcampaign',
            name='approved_by_name',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='textcampaign',
            name='declined_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='textcampaign',
            name='declined_by_name',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AlterField(
            model_name='textcampaign',
            name='status',
            field=models.CharField(
                choices=[
                    ('needs_approval', 'Waiting for an admin'),
                    ('declined', 'Not sent'),
                    ('sending', 'Sending'),
                    ('sent', 'Sent'),
                ],
                default='needs_approval',
                max_length=20,
            ),
        ),
    ]
