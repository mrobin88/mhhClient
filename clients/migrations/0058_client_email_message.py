from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('clients', '0057_classtemplate_guard_card_class_types'),
    ]

    operations = [
        migrations.CreateModel(
            name='ClientEmailMessage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('purpose', models.CharField(choices=[('class_confirmation', 'Class confirmation'), ('class_update', 'Class update'), ('general', 'General')], default='general', max_length=30)),
                ('subject', models.CharField(max_length=200)),
                ('body', models.TextField()),
                ('to_email', models.CharField(max_length=254)),
                ('status', models.CharField(choices=[('sent', 'Sent'), ('failed', 'Failed')], default='sent', max_length=20)),
                ('error_message', models.TextField(blank=True)),
                ('dedupe_key', models.CharField(blank=True, max_length=120, null=True, unique=True)),
                ('sent_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('client', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='email_messages', to='clients.client')),
            ],
            options={
                'verbose_name': 'Client Email',
                'verbose_name_plural': 'Client Emails',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddIndex(
            model_name='clientemailmessage',
            index=models.Index(fields=['client', 'created_at'], name='clients_cli_client__email_idx'),
        ),
    ]
