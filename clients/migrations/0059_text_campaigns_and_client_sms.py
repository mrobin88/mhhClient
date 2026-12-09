# Everyone starts with SMS checked. Staff uncheck people who should not
# get a text-everyone send.

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('clients', '0058_client_email_message'),
    ]

    operations = [
        migrations.AddField(
            model_name='client',
            name='sms',
            field=models.BooleanField(
                db_index=True,
                default=True,
                help_text=(
                    'Checked people are included when staff sends a text to everyone. '
                    'Uncheck to leave this person out of future texts.'
                ),
                verbose_name='SMS',
            ),
        ),
        migrations.AlterField(
            model_name='clienttextmessage',
            name='purpose',
            field=models.CharField(
                choices=[
                    ('progress_followup', 'Progress follow-up'),
                    ('class_confirmation', 'Class confirmation'),
                    ('class_update', 'Class update'),
                    ('assignment', 'Assignment'),
                    ('pitstop_application', 'Pit Stop application'),
                    ('campaign', 'Text everyone'),
                    ('general', 'General'),
                ],
                default='general',
                max_length=30,
            ),
        ),
        migrations.CreateModel(
            name='TextCampaign',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=120)),
                ('body', models.TextField()),
                ('status', models.CharField(choices=[('sending', 'Sending'), ('sent', 'Sent')], default='sending', max_length=20)),
                ('created_by_name', models.CharField(blank=True, max_length=100)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='text_campaigns', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'Text campaign',
                'verbose_name_plural': 'Text campaigns',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='TextCampaignRecipient',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('phone', models.CharField(blank=True, max_length=20)),
                ('status', models.CharField(choices=[('pending', 'Waiting to send'), ('sent', 'Sent'), ('failed', 'Failed'), ('skipped', 'Same phone')], default='pending', max_length=20)),
                ('error_message', models.TextField(blank=True)),
                ('sent_at', models.DateTimeField(blank=True, null=True)),
                ('reply_body', models.TextField(blank=True)),
                ('replied_at', models.DateTimeField(blank=True, null=True)),
                ('note', models.CharField(blank=True, max_length=280)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('campaign', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='recipients', to='clients.textcampaign')),
                ('client', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='text_campaign_recipients', to='clients.client')),
                ('text_message', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='campaign_recipients', to='clients.clienttextmessage')),
            ],
            options={
                'verbose_name': 'Text campaign recipient',
                'verbose_name_plural': 'Text campaign recipients',
                'ordering': ['client__last_name', 'client__first_name', 'id'],
            },
        ),
        migrations.AddIndex(
            model_name='textcampaignrecipient',
            index=models.Index(fields=['campaign', 'status'], name='clients_txt_camp_status_idx'),
        ),
        migrations.AddConstraint(
            model_name='textcampaignrecipient',
            constraint=models.UniqueConstraint(fields=('campaign', 'client'), name='uniq_text_campaign_client'),
        ),
    ]
