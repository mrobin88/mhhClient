import json
import shutil
import tempfile
from datetime import date, time, timedelta  # date used for note_date tests
from io import StringIO
from unittest.mock import patch

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, override_settings
from django.test import Client as DjangoTestClient
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from clients.admin import ClientAdmin
from clients.models import CaseNote, Client
from clients.models import Document, DocumentUploadInvite, PitStopApplication
from clients.models_classes import ClassEnrollment, ClassSession, ClassTemplate
from clients.notifications import _to_e164_us, _compose_sms_body, send_phone_text_message
from clients.models_extensions import (
    ClientEmailMessage,
    ClientTextMessage,
    WorkerAccount,
    WorkerDailyFeedback,
    WorkerTimePunch,
    WorkSite,
    ApplicantStaleAlert,
)
from clients.worker_views import WorkerSession
from clients.teams_alerts import send_stale_applicant_alerts


TEST_MEDIA_ROOT = tempfile.mkdtemp()
UPLOAD_TEST_MEDIA_ROOT = tempfile.mkdtemp()
TEST_SSN_KEY = 'MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA='


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class WorkerTimePunchTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.api = APIClient()
        self.client_record = Client.objects.create(
            first_name='Test',
            last_name='Worker',
            phone='4155551212',
            email='worker@example.com',
            gender='M',
            training_interest='pit_stop',
            status='active',
        )
        self.worker = WorkerAccount(
            client=self.client_record,
            phone='4155551212',
            worker_status=WorkerAccount.STATUS_ACTIVE,
        )
        self.worker.set_pin('1212')
        self.worker.save()
        self.site = WorkSite.objects.create(
            name='Mission Pit Stop',
            address='123 Mission St',
            latitude=37.7749,
            longitude=-122.4194,
            typical_start_time=time(8, 0),
            typical_end_time=time(16, 0),
        )
        token = WorkerSession.create_session(self.worker)
        self.api.credentials(HTTP_AUTHORIZATION=f'Token {token}')

    def test_worker_can_list_active_work_sites(self):
        response = self.api.get('/api/worker/work-sites/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['id'], self.site.id)

    @patch('clients.worker_views.fetch_static_map_image')
    def test_worker_can_clock_in_with_location_snapshot(self, map_mock):
        from django.core.files.base import ContentFile

        map_mock.return_value = ContentFile(b'fakepng', name='map.png')
        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'clock_in',
                'location_label': 'Mission St & 16th St',
                'map_latitude': '37.7749',
                'map_longitude': '-122.4194',
            },
            format='multipart',
        )

        self.assertEqual(response.status_code, 201)
        punch = WorkerTimePunch.objects.get()
        self.assertEqual(punch.worker_account, self.worker)
        self.assertEqual(punch.clock_in_location_label, 'Mission St & 16th St')
        self.assertTrue(bool(punch.clock_in_map_image))
        self.assertIsNone(punch.clock_out_at)

    def test_worker_clock_in_requires_location_services(self):
        response = self.api.post(
            '/api/worker/time-punch/',
            {'action': 'clock_in'},
            format='multipart',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('location', response.data['error'].lower())

    def test_worker_can_clock_in_with_explicit_work_site(self):
        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'clock_in',
                'work_site_id': self.site.pk,
                'geolocation': (
                    '{"status":"captured","latitude":37.7749,'
                    '"longitude":-122.4194,"accuracy":20}'
                ),
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, 201)
        punch = WorkerTimePunch.objects.get()
        self.assertEqual(punch.work_site, self.site)

    def test_worker_clock_context_includes_active_punch(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now(),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_in_geo_basic_note='Captured with accuracy 25m',
        )

        response = self.api.get('/api/worker/time-punch/')

        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.data['active_punch'])
        self.assertEqual(len(response.data['punches']), 1)
        self.assertIn('today_hours', response.data)
        self.assertIn('week_hours', response.data)

    def test_worker_clock_context_returns_completed_hours_summary(self):
        # Two completed punches today: 2h + 1.5h. Open punches excluded.
        now = timezone.now().replace(microsecond=0)
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=now - timedelta(hours=6),
            clock_out_at=now - timedelta(hours=4),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=now - timedelta(hours=3),
            clock_out_at=now - timedelta(hours=1, minutes=30),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        # Open punch should NOT contribute to today_hours (server returns completed only).
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=now - timedelta(minutes=30),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )

        response = self.api.get('/api/worker/time-punch/')

        self.assertEqual(response.status_code, 200)
        # 2h + 1.5h = 3.5 hours. Allow tiny rounding wiggle.
        self.assertAlmostEqual(float(response.data['today_hours']), 3.5, places=2)
        self.assertAlmostEqual(float(response.data['week_hours']), 3.5, places=2)
        self.assertIsNotNone(response.data['active_punch'])

    def test_worker_can_clock_out(self):
        punch = WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now(),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_in_geo_basic_note='Captured with accuracy 25m',
        )

        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'clock_out',
                'work_site_id': self.site.pk,
                'geolocation': (
                    '{"status":"captured","latitude":37.7749,'
                    '"longitude":-122.4194,"accuracy":25,'
                    '"timestamp":"2026-05-13T20:30:00Z"}'
                ),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        punch.refresh_from_db()
        self.assertIsNotNone(punch.clock_out_at)

    def test_worker_lunch_flow_subtracts_from_net_hours(self):
        punch = WorkerTimePunch.objects.create(
            worker_account=self.worker,
            clock_in_at=timezone.now() - timedelta(hours=3),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        geo = (
            '{"status":"captured","latitude":37.7749,'
            '"longitude":-122.4194,"accuracy":20,'
            '"timestamp":"2026-05-28T19:00:00Z"}'
        )

        start = self.api.post(
            '/api/worker/time-punch/',
            {'action': 'start_lunch', 'geolocation': geo},
            format='json',
        )
        self.assertEqual(start.status_code, 200)
        punch.refresh_from_db()
        self.assertTrue(punch.is_on_lunch)

        # Can't clock out while on lunch.
        blocked = self.api.post(
            '/api/worker/time-punch/',
            {'action': 'clock_out', 'geolocation': geo},
            format='json',
        )
        self.assertEqual(blocked.status_code, 400)
        self.assertIn('lunch', blocked.data['error'].lower())

        # End lunch, then make it a 30-min lunch for deterministic math.
        end = self.api.post(
            '/api/worker/time-punch/',
            {'action': 'end_lunch', 'geolocation': geo},
            format='json',
        )
        self.assertEqual(end.status_code, 200)
        punch.refresh_from_db()
        punch.lunch_start_at = punch.clock_out_at or timezone.now()
        # Force a known 30-minute lunch window.
        punch.lunch_start_at = timezone.now() - timedelta(hours=4)
        punch.lunch_end_at = punch.lunch_start_at + timedelta(minutes=30)
        punch.clock_out_at = punch.clock_in_at + timedelta(hours=8)
        punch.save()
        punch.refresh_from_db()
        self.assertEqual(punch.lunch_minutes, 30)
        # 8h worked − 0.5h lunch = 7.5h net.
        self.assertAlmostEqual(punch.net_hours, 7.5, places=2)

    def test_open_punch_past_eight_hours_closes_on_fetch(self):
        punch = WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=9),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        punch.lunch_start_at = punch.clock_in_at + timedelta(hours=7, minutes=30)
        punch.save(update_fields=['lunch_start_at'])

        response = self.api.get('/api/worker/time-punch/')

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['active_punch'])
        punch.refresh_from_db()
        self.assertIsNotNone(punch.clock_out_at)
        self.assertEqual(punch.clock_out_at, punch.clock_in_at + timedelta(hours=8))
        self.assertEqual(punch.lunch_end_at, punch.clock_out_at)
        self.assertEqual(punch.lunch_minutes, 30)
        self.assertAlmostEqual(punch.net_hours, 7.5, places=2)
        self.assertAlmostEqual(float(response.data['week_hours']), 7.5, places=2)

    def test_clock_out_after_eight_hours_is_capped(self):
        punch = WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=10),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )

        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'clock_out',
                'geolocation': (
                    '{"status":"captured","latitude":37.7749,'
                    '"longitude":-122.4194,"accuracy":25}'
                ),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        punch.refresh_from_db()
        self.assertEqual(punch.clock_out_at, punch.clock_in_at + timedelta(hours=8))
        self.assertAlmostEqual(punch.net_hours, 8.0, places=2)
        self.assertLessEqual(punch.net_hours, 8.0)

    def test_stale_open_punch_does_not_block_next_clock_in(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=9),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )

        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'clock_in',
                'work_site_id': self.site.pk,
                'geolocation': (
                    '{"status":"captured","latitude":37.7749,'
                    '"longitude":-122.4194,"accuracy":20}'
                ),
            },
            format='json',
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            WorkerTimePunch.objects.filter(worker_account=self.worker).count(),
            2,
        )
        stale = WorkerTimePunch.objects.filter(
            worker_account=self.worker,
            clock_out_at__isnull=False,
        ).get()
        self.assertAlmostEqual(stale.net_hours, 8.0, places=2)

    def test_net_hours_never_exceed_eight(self):
        punch = WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=12),
            clock_out_at=timezone.now(),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=True,
        )
        self.assertAlmostEqual(punch.net_hours, 8.0, places=2)

    def test_start_lunch_requires_clock_in(self):
        response = self.api.post(
            '/api/worker/time-punch/',
            {
                'action': 'start_lunch',
                'geolocation': (
                    '{"status":"captured","latitude":37.7749,'
                    '"longitude":-122.4194,"accuracy":20}'
                ),
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_start_lunch_requires_location_services(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            clock_in_at=timezone.now() - timedelta(hours=2),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        response = self.api.post(
            '/api/worker/time-punch/',
            {'action': 'start_lunch'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('location', response.data['error'].lower())

    def test_worker_can_submit_simple_incident_report(self):
        response = self.api.post(
            '/api/worker/incident-report/',
            {
                'occurred_at': '2026-06-25T09:30',
                'involved_people': 'Customer and Pit Stop worker',
                'brief_description': 'Customer slipped near the sink.',
                'what_happened': 'Customer slipped near the sink and we cleaned it.',
                'where_happened': 'Restroom sink area',
                'why_happened': 'Water on the floor',
                'actions_taken': 'Checked on customer and cleaned the floor.',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        note = CaseNote.objects.latest('created_at')
        self.assertEqual(note.client_id, self.client_record.id)
        self.assertIn('Worker Incident Report', note.content)
        self.assertIn(f'Reporting person: {self.client_record.full_name}', note.content)
        self.assertIn('When it happened: 2026-06-25T09:30', note.content)

    def test_worker_incident_report_requires_fields(self):
        response = self.api.post(
            '/api/worker/incident-report/',
            {
                'occurred_at': '',
                'involved_people': '',
                'brief_description': '',
                'what_happened': '',
                'where_happened': '',
                'why_happened': '',
                'actions_taken': '',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn('occurred_at', response.data)
        self.assertIn('involved_people', response.data)

    def test_worker_can_update_profile_goals(self):
        response = self.api.patch(
            '/api/worker/profile/update/',
            {
                'short_profile': 'I like customer-facing work and team environments.',
                'long_term_career_goals': 'I want to become a lead supervisor.',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.worker.refresh_from_db()
        self.assertIn('team environments', self.worker.short_profile)
        self.assertIn('lead supervisor', self.worker.long_term_career_goals)

    def test_worker_daily_feedback_upserts_for_today(self):
        create_response = self.api.post(
            '/api/worker/daily-feedback/',
            {'feedback_text': 'Good day, but needed more gloves.'},
            format='json',
        )
        self.assertEqual(create_response.status_code, 201)
        self.assertEqual(WorkerDailyFeedback.objects.count(), 1)

        update_response = self.api.post(
            '/api/worker/daily-feedback/',
            {'feedback_text': 'Update: supplies arrived and shift ended smoothly.'},
            format='json',
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertEqual(WorkerDailyFeedback.objects.count(), 1)

        feedback = WorkerDailyFeedback.objects.get(worker_account=self.worker)
        self.assertIn('supplies arrived', feedback.feedback_text)

    def test_worker_daily_feedback_get_returns_recent_entries(self):
        WorkerDailyFeedback.objects.create(
            worker_account=self.worker,
            feedback_date=timezone.localdate() - timedelta(days=1),
            feedback_text='Yesterday feedback entry',
        )
        WorkerDailyFeedback.objects.create(
            worker_account=self.worker,
            feedback_date=timezone.localdate(),
            feedback_text='Today feedback entry',
        )
        response = self.api.get('/api/worker/daily-feedback/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['today_feedback']['feedback_text'], 'Today feedback entry')
        self.assertGreaterEqual(len(response.data['recent_feedback']), 2)

    def test_worker_dashboard_summary_includes_incident_counts(self):
        CaseNote.objects.create(
            client=self.client_record,
            staff_member='Worker Portal',
            note_type='general',
            content='Worker Incident Report\nSupervisor: Test\nWhat happened: One',
        )
        CaseNote.objects.create(
            client=self.client_record,
            staff_member='Worker Portal',
            note_type='general',
            content='Worker Incident Report\nSupervisor: Test\nWhat happened: Two',
        )
        WorkerDailyFeedback.objects.create(
            worker_account=self.worker,
            feedback_date=timezone.localdate(),
            feedback_text='Daily check-in',
        )
        response = self.api.get('/api/worker/dashboard-summary/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['incident_reports_today'], 2)
        self.assertTrue(response.data['has_feedback_today'])

    def test_dashboard_summary_treats_stale_punch_as_clocked_out(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=9),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
        )
        response = self.api.get('/api/worker/dashboard-summary/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data['is_clocked_in'])

    def _login_superuser(self):
        User = get_user_model()
        admin_user = User.objects.create_superuser(
            username='timepunch_admin',
            email='admin@example.com',
            password='supersecure123!',
        )
        client = DjangoTestClient()
        assert client.login(username=admin_user.username, password='supersecure123!')
        return client

    def test_pitstop_hours_csv_includes_completed_punch(self):
        clock_in = timezone.now().replace(microsecond=0) - timedelta(hours=5)
        clock_out = clock_in + timedelta(hours=4, minutes=30)
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=clock_in,
            clock_out_at=clock_out,
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_in_geo_basic_note='Captured with accuracy 20m',
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=True,
            clock_out_geo_basic_note='Captured with accuracy 22m',
            clock_in_latitude=37.7749,
            clock_in_longitude=-122.4194,
            clock_out_latitude=37.7749,
            clock_out_longitude=-122.4194,
        )

        client = self._login_superuser()
        url = reverse('pitstop-hours-report-csv')
        response = client.get(url)

        self.assertEqual(response.status_code, 200)
        body = response.content.decode('utf-8')
        header = body.strip().splitlines()[0]
        # Accountant-friendly column order leads with the worker name.
        self.assertTrue(header.startswith('Worker Name,Date,Clock In,'))
        self.assertIn('Hours', body)
        self.assertIn('Status', body)
        self.assertIn('Test Worker', body)
        self.assertIn('Mission Pit Stop', body)
        self.assertIn('4.50', body)
        self.assertIn('Complete', body)

    def test_pitstop_hours_csv_caps_long_punch_at_eight_hours(self):
        clock_in = timezone.now().replace(microsecond=0) - timedelta(hours=13)
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=clock_in,
            clock_out_at=clock_in + timedelta(hours=12),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=True,
        )

        client = self._login_superuser()
        response = client.get(reverse('pitstop-hours-report-csv') + '?only_complete=1')

        self.assertEqual(response.status_code, 200)
        body = response.content.decode('utf-8')
        self.assertIn('8.00', body)
        self.assertNotIn('12.00', body)

    def test_pitstop_hours_csv_skips_open_punch_when_only_complete(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=1),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_in_geo_basic_note='Captured with accuracy 18m',
        )

        client = self._login_superuser()
        response = client.get(reverse('pitstop-hours-report-csv') + '?only_complete=1')

        self.assertEqual(response.status_code, 200)
        body = response.content.decode('utf-8')
        rows = [line for line in body.strip().splitlines() if line]
        self.assertEqual(len(rows), 1)
        self.assertIn('Worker Name', rows[0])

    def test_pitstop_hours_printable_html_for_fiscal_review(self):
        clock_in = timezone.now().replace(microsecond=0) - timedelta(hours=5)
        clock_out = clock_in + timedelta(hours=4, minutes=30)
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=clock_in,
            clock_out_at=clock_out,
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=True,
        )
        client = self._login_superuser()
        response = client.get(reverse('pitstop-hours-printable') + '?only_complete=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/html; charset=utf-8')
        body = response.content.decode('utf-8')
        self.assertIn('Mission Hiring Hall', body)
        self.assertIn('By worker (for payroll review)', body)
        self.assertIn('Test Worker', body)
        self.assertIn('4.50', body)

    def test_pitstop_hours_package_zip_downloads(self):
        clock_in = timezone.now().replace(microsecond=0) - timedelta(hours=3)
        clock_out = clock_in + timedelta(hours=2)
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=clock_in,
            clock_out_at=clock_out,
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=True,
        )
        client = self._login_superuser()
        response = client.get(reverse('pitstop-hours-package') + '?only_complete=1')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')

    @override_settings(
        STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage',
        STORAGES={
            'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
            'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
        },
    )
    def test_worker_time_punch_admin_change_list_shows_compact_columns(self):
        WorkerTimePunch.objects.create(
            worker_account=self.worker,
            work_site=self.site,
            clock_in_at=timezone.now() - timedelta(hours=2),
            clock_out_at=timezone.now(),
            clock_in_geo_status='captured',
            clock_in_geo_basic_ok=True,
            clock_in_geo_basic_note='Captured with accuracy 20m',
            clock_out_geo_status='captured',
            clock_out_geo_basic_ok=False,
            clock_out_geo_basic_note='Outside site geofence (300m > 183m)',
        )

        client = self._login_superuser()
        response = client.get('/admin/clients/workertimepunch/')

        self.assertEqual(response.status_code, 200)
        body = response.content.decode('utf-8')
        self.assertIn('Hours', body)
        self.assertIn('Location', body)


class ClientAdminTextMissingDocumentsTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.admin = ClientAdmin(Client, self.site)
        self.client_record = Client.objects.create(
            first_name='Missing',
            last_name='Docs',
            phone='4155552222',
            email='missing@example.com',
            gender='F',
        )

    @override_settings(
        AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
        AZURE_COMMUNICATION_SMS_FROM='+15555550123',
        SMS_FORCE_EMAIL_BACKUP=True,
        SMS_FOLLOWUP_ENABLED=True,
    )
    @patch('clients.notifications.send_text_message')
    @patch('clients.admin.send_mail')
    def test_text_missing_documents_action_sends_sms_for_clients_with_missing_required_docs(self, send_mail_mock, send_text_mock):
        class Log:
            status = ClientTextMessage.STATUS_SENT

        send_text_mock.return_value = (Log(), True)
        send_mail_mock.return_value = 1

        # Only intake is present; resume/id/consent should still be requested.
        Document.objects.create(
            client=self.client_record,
            title='Intake Form',
            doc_type='intake',
            file=SimpleUploadedFile('intake.pdf', b'pdf', content_type='application/pdf'),
            uploaded_by='staff',
        )

        request = type('Req', (), {'user': None})()
        with patch.object(self.admin, 'message_user'):
            self.admin.text_missing_documents(request, Client.objects.filter(pk=self.client_record.pk))

        send_text_mock.assert_called_once()
        kwargs = send_text_mock.call_args.kwargs
        self.assertEqual(kwargs['client'], self.client_record)
        self.assertIn('Resume', kwargs['body'])
        self.assertIn('Government ID', kwargs['body'])
        self.assertIn('Consent Form', kwargs['body'])
        self.assertNotIn('Intake Form', kwargs['body'])
        send_mail_mock.assert_called_once()

    @override_settings(
        AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
        AZURE_COMMUNICATION_SMS_FROM='+15555550123',
        SMS_FOLLOWUP_ENABLED=False,
    )
    @patch('clients.notifications.send_text_message')
    def test_reminder_texts_stay_off_so_class_signup_is_the_only_text(self, send_text_mock):
        request = type('Req', (), {'user': None})()
        with patch.object(self.admin, 'message_user') as message_user:
            self.admin.text_missing_documents(request, Client.objects.filter(pk=self.client_record.pk))

        send_text_mock.assert_not_called()
        self.assertIn('turned off', message_user.call_args.args[1])


class SmsPhoneFormattingTests(TestCase):
    def test_to_e164_us_formats_common_us_phone_inputs(self):
        self.assertEqual(_to_e164_us('(925) 550-7522'), '+19255507522')
        self.assertEqual(_to_e164_us('+1 (925) 550-7522'), '+19255507522')
        self.assertEqual(_to_e164_us('925-550-7522 ext 14'), '+19255507522')
        self.assertEqual(_to_e164_us('1-925-550-7522 x99'), '+19255507522')

    def test_to_e164_us_rejects_invalid_short_values(self):
        self.assertEqual(_to_e164_us('925-550'), '')

    @override_settings(SMS_APPEND_COMPLIANCE_FOOTER=True, SMS_COMPLIANCE_FOOTER=' Reply STOP to opt out.')
    def test_compose_sms_body_appends_footer(self):
        body = _compose_sms_body('Mission Hiring Hall update.')
        self.assertTrue(body.endswith('Reply STOP to opt out.'))


class SmsInternalOnlyGuardrailTests(TestCase):
    def setUp(self):
        self.client_record = Client.objects.create(
            first_name='Allowed',
            last_name='Recipient',
            phone='9255501111',
            email='allowed@example.com',
            gender='F',
        )

    @override_settings(SMS_INTERNAL_ONLY=True)
    def test_internal_only_blocks_unknown_phone(self):
        ok, detail = send_phone_text_message(phone='9255509999', body='Test')
        self.assertFalse(ok)
        self.assertIn('allowlisted', detail)

    @override_settings(SMS_INTERNAL_ONLY=True, AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake', AZURE_COMMUNICATION_SMS_FROM='+15555550123')
    @patch('clients.notifications._sms_client')
    def test_internal_only_allows_known_phone(self, sms_client_mock):
        class SmsResult:
            successful = True
            message_id = 'msg-123'

        sms_client_mock.return_value.send.return_value = [SmsResult()]
        ok, detail = send_phone_text_message(phone='9255501111', body='Test')
        self.assertTrue(ok)
        self.assertIn('+19255501111', detail)


class StaffClassManagementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='jrt_editor',
            password='staffpass123',
            role='case_manager',
        )
        self.http = DjangoTestClient()
        self.http.login(username='jrt_editor', password='staffpass123')
        self.template = ClassTemplate.objects.create(
            name='JRT',
            category='job_readiness',
            start_time=time(9, 0),
            end_time=time(11, 0),
            capacity=12,
        )
        self.session = ClassSession.objects.create(
            template=self.template,
            session_date=timezone.localdate() + timedelta(days=2),
            start_time=time(9, 0),
            end_time=time(11, 0),
            capacity=12,
        )

    def test_staff_can_edit_and_deactivate_template(self):
        response = self.http.patch(
            f'/api/staff/classes/templates/{self.template.pk}/',
            data=json.dumps({'name': 'JRT Cohort A', 'capacity': 18, 'is_active': False}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(self.template.name, 'JRT Cohort A')
        self.assertEqual(self.template.capacity, 18)
        self.assertFalse(self.template.is_active)

    def test_guard_card_calendar_class_must_be_orientation_or_required_training(self):
        session_date = (timezone.localdate() + timedelta(days=4)).isoformat()
        rejected = self.http.post(
            '/api/staff/classes/templates/create/',
            data=json.dumps({
                'name': 'Tuesday guards',
                'program': 'guard_card',
                'category': 'training',
                'recurrence': 'none',
                'session_date': session_date,
                'start_time': '09:00',
                'end_time': '12:00',
                'capacity': 20,
            }),
            content_type='application/json',
        )
        self.assertEqual(rejected.status_code, 400)
        self.assertIn('category', rejected.json())

        created = self.http.post(
            '/api/staff/classes/templates/create/',
            data=json.dumps({
                'name': 'Tuesday guards',
                'program': 'guard_card',
                'category': 'guard_required',
                'recurrence': 'none',
                'session_date': session_date,
                'start_time': '09:00',
                'end_time': '12:00',
                'capacity': 20,
            }),
            content_type='application/json',
        )
        self.assertEqual(created.status_code, 201, created.content)
        template = ClassTemplate.objects.get(pk=created.json()['template']['id'])
        self.assertEqual(template.category, 'guard_required')
        self.assertEqual(template.name, 'Guard Card Required Training')

    def test_staff_can_set_class_program(self):
        response = self.http.patch(
            f'/api/staff/classes/templates/{self.template.pk}/',
            data=json.dumps({'program': 'citybuild'}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(self.template.program, 'citybuild')
        self.assertEqual(response.json()['template']['program_display'], 'City Build')

    def test_staff_upcoming_can_filter_by_program(self):
        citybuild_template = ClassTemplate.objects.create(
            name='City Build Info',
            program='citybuild',
            category='orientation',
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        ClassSession.objects.create(
            template=citybuild_template,
            session_date=timezone.localdate() + timedelta(days=3),
            start_time=time(10, 0),
            end_time=time(11, 0),
            capacity=15,
        )

        response = self.http.get('/api/staff/classes/upcoming/?program=citybuild')
        self.assertEqual(response.status_code, 200)
        names = [row['template_name'] for row in response.json()['results']]
        self.assertEqual(names, ['City Build Info'])

    def test_staff_can_edit_and_cancel_session(self):
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({
                'location': 'Room 4',
                'capacity': 15,
                'status': 'cancelled',
            }),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.session.refresh_from_db()
        self.assertEqual(self.session.location, 'Room 4')
        self.assertEqual(self.session.capacity, 15)
        self.assertEqual(self.session.status, 'cancelled')

    def test_session_capacity_cannot_drop_below_enrollment(self):
        client = Client.objects.create(
            first_name='Class',
            last_name='Member',
            phone='4155551000',
            gender='P',
        )
        ClassEnrollment.objects.create(session=self.session, client=client)
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({'capacity': 0}),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('capacity', response.json())


class StaffClientCreateTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='referral_staff',
            password='staffpass123',
            role='case_manager',
        )
        self.http = DjangoTestClient()
        self.http.login(username='referral_staff', password='staffpass123')
        self.payload = {
            'first_name': 'New',
            'last_name': 'Referral',
            'phone': '(415) 555-2211',
            'email': 'new.referral@example.com',
            'gender': 'P',
            'training_interest': 'citybuild',
            'referral_source': 'community_org',
        }

    def test_staff_can_create_minimal_citybuild_client(self):
        response = self.http.post(
            '/api/staff/clients/create/',
            data=json.dumps(self.payload),
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.training_interest, 'citybuild')
        self.assertTrue(client.staff_name)

    def test_duplicate_requires_explicit_confirmation(self):
        Client.objects.create(**self.payload)
        response = self.http.post(
            '/api/staff/clients/create/',
            data=json.dumps(self.payload),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(response.json()['requires_confirmation'])

        confirmed = self.http.post(
            '/api/staff/clients/create/',
            data=json.dumps({**self.payload, 'confirm_duplicate': True}),
            content_type='application/json',
        )
        self.assertEqual(confirmed.status_code, 201)
        self.assertEqual(Client.objects.count(), 2)


@override_settings(
    MEDIA_ROOT=UPLOAD_TEST_MEDIA_ROOT,
    PUBLIC_APP_BASE_URL='https://public.example.test',
)
class DocumentUploadInviteTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='document_outreach',
            password='staffpass123',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='City',
            last_name='Builder',
            phone='4155554400',
            email='builder@example.com',
            gender='P',
            training_interest='citybuild',
        )
        self.http = DjangoTestClient()
        self.http.login(username='document_outreach', password='staffpass123')

    def test_staff_issues_scoped_link_and_client_uploads(self):
        issued = self.http.post(
            f'/api/staff/clients/{self.client_record.pk}/upload-invites/',
            data=json.dumps({
                'doc_types': ['id', 'cb_application'],
                'delivery': 'copy',
                'expires_days': 7,
            }),
            content_type='application/json',
        )
        self.assertEqual(issued.status_code, 201)
        link = issued.json()['link']
        token = link.rsplit('/', 1)[-1]
        self.assertNotIn(token, DocumentUploadInvite.objects.get().token_hash)

        public = APIClient()
        detail = public.get(f'/api/document-upload/{token}/')
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()['first_name'], 'City')
        self.assertNotIn('last_name', detail.json())

        upload = public.post(
            f'/api/document-upload/{token}/',
            {
                'doc_type': 'id',
                'file': SimpleUploadedFile('id.pdf', b'%PDF-fake', content_type='application/pdf'),
            },
            format='multipart',
        )
        self.assertEqual(upload.status_code, 201)
        self.assertTrue(self.client_record.documents.filter(doc_type='id').exists())
        invite = DocumentUploadInvite.objects.get()
        invite.refresh_from_db()
        self.assertEqual(invite.upload_count, 1)

    def test_staff_document_list_marks_missing_and_on_file(self):
        Document.objects.create(
            client=self.client_record,
            title='Driver license',
            doc_type='id',
            file=SimpleUploadedFile('id.pdf', b'%PDF-fake', content_type='application/pdf'),
            uploaded_by='staff',
        )
        response = self.http.get(f'/api/staff/clients/{self.client_record.pk}/upload-invites/')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        by_value = {item['value']: item for item in body['checklist']}
        self.assertTrue(by_value['id']['present'])
        self.assertFalse(by_value['cb_application']['present'])
        self.assertEqual(body['files'][0]['doc_type'], 'id')
        self.assertGreater(body['missing_count'], 0)

    def test_link_rejects_unrequested_type_and_revocation(self):
        invite, token = DocumentUploadInvite.issue(
            client=self.client_record,
            allowed_doc_types=['id'],
            created_by=self.staff,
        )
        public = APIClient()
        wrong = public.post(
            f'/api/document-upload/{token}/',
            {
                'doc_type': 'cb_ssn_card',
                'file': SimpleUploadedFile('ssn.pdf', b'%PDF-fake', content_type='application/pdf'),
            },
            format='multipart',
        )
        self.assertEqual(wrong.status_code, 400)

        invite.revoked_at = timezone.now()
        invite.save(update_fields=['revoked_at'])
        expired = public.get(f'/api/document-upload/{token}/')
        self.assertEqual(expired.status_code, 410)
        self.assertEqual(expired.json()['code'], 'revoked')

    def test_a_past_expiry_date_does_not_block_the_upload(self):
        invite, token = DocumentUploadInvite.issue(
            client=self.client_record,
            allowed_doc_types=['id'],
            created_by=self.staff,
        )
        invite.expires_at = timezone.now() - timedelta(days=1)
        invite.save(update_fields=['expires_at'])
        public = APIClient()
        response = public.get(f'/api/document-upload/{token}/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['first_name'], 'City')

    def test_trailing_sms_junk_on_the_token_still_opens_the_link(self):
        _invite, token = DocumentUploadInvite.issue(
            client=self.client_record,
            allowed_doc_types=['id'],
            created_by=self.staff,
        )
        public = APIClient()
        response = public.get(f'/api/document-upload/{token}./')
        self.assertEqual(response.status_code, 200)

    @patch('clients.upload_invite_views.send_text_message')
    def test_text_puts_the_upload_url_first(self, send_mock):
        class Log:
            STATUS_FAILED = 'failed'
            status = 'sent'

        send_mock.return_value = (Log(), True)
        issued = self.http.post(
            f'/api/staff/clients/{self.client_record.pk}/upload-invites/',
            data=json.dumps({
                'doc_types': ['id'],
                'delivery': 'sms',
            }),
            content_type='application/json',
        )
        self.assertEqual(issued.status_code, 201)
        link = issued.json()['link']
        message = send_mock.call_args.args[1]
        self.assertTrue(message.startswith(link), message)
        self.assertNotIn('by ', message.split('\n', 1)[0])

    def test_a_phone_photo_without_a_filename_suffix_still_uploads(self):
        _invite, token = DocumentUploadInvite.issue(
            client=self.client_record,
            allowed_doc_types=['id'],
            created_by=self.staff,
        )
        public = APIClient()
        response = public.post(
            f'/api/document-upload/{token}/',
            {
                'doc_type': 'id',
                'file': SimpleUploadedFile('image', b'\xff\xd8\xff fakejpeg', content_type='image/jpeg'),
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, 201)
        stored = self.client_record.documents.get(doc_type='id')
        self.assertTrue(stored.file.name.endswith('.jpg'))


@override_settings(
    MEDIA_ROOT=TEST_MEDIA_ROOT,
    STATICFILES_STORAGE='django.contrib.staticfiles.storage.StaticFilesStorage',
    STORAGES={
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    },
)
class ClientAdminChangeViewTests(TestCase):
    """Client admin change must not HEAD-check every Azure blob on page load."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_superuser(
            username='admin',
            password='testpass123',
            email='admin@example.com',
        )
        self.django_client = DjangoTestClient()
        self.django_client.force_login(self.staff)
        self.client_record = Client.objects.create(
            first_name='Davis',
            last_name='Example',
            phone='4155559999',
            email='davis@example.com',
            gender='M',
            training_interest='general',
            status='active',
        )
        self.client_record.resume = SimpleUploadedFile('resume.pdf', b'%PDF-1.4 resume')
        self.client_record.save()
        for idx in range(8):
            Document.objects.create(
                client=self.client_record,
                title=f'Document {idx}',
                doc_type='other',
                file=SimpleUploadedFile(f'doc{idx}.jpg', b'jpeg-bytes'),
                uploaded_by='admin',
            )

    @patch('clients.storage.blob_exists')
    def test_client_change_page_loads_without_azure_blob_checks(self, blob_exists_mock):
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        blob_exists_mock.assert_not_called()
        self.assertContains(response, 'documents hub')
        self.assertContains(response, 'Document checklist')
        self.assertNotContains(response, 'Supporting Documents')

    def test_client_documents_hub_lists_files_without_blob_checks(self):
        url = reverse('admin:clients_client_documents', args=[self.client_record.pk])
        with patch('clients.storage.blob_exists') as blob_exists_mock:
            response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        blob_exists_mock.assert_not_called()
        self.assertContains(response, 'Download')
        self.assertContains(response, 'Government ID')

    def test_citybuild_client_change_uses_slim_files_section(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'City Build Files')
        self.assertContains(response, 'City Build files hub')
        self.assertNotContains(response, 'Panel 1')
        self.assertNotContains(response, 'Upload client resume')

    def test_capsa_client_change_has_no_academy_checklist(self):
        self.client_record.training_interest = 'capsa'
        self.client_record.save(update_fields=['training_interest'])
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'City Build Files')
        self.assertNotContains(response, 'City Build files hub')

    def test_citybuild_checklist_admin_changelist(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        url = reverse('admin:clients_citybuildfilechecklist_changelist')
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Davis Example')

    def test_worker_account_add_uses_client_autocomplete(self):
        self.client_record.training_interest = 'pit_stop'
        self.client_record.save(update_fields=['training_interest'])
        add_url = reverse('admin:clients_workeraccount_add')
        response = self.django_client.get(add_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'autocomplete')
        self.assertNotContains(response, 'is_available')

        ac_response = self.django_client.get(
            '/admin/autocomplete/',
            {
                'term': 'Davis',
                'app_label': 'clients',
                'model_name': 'workeraccount',
                'field_name': 'client',
            },
        )
        self.assertEqual(ac_response.status_code, 200)
        self.assertContains(ac_response, 'Davis')

        Client.objects.create(
            first_name='General',
            last_name='Only',
            phone='4155558888',
            gender='M',
            training_interest='general',
        )
        ac_response = self.django_client.get(
            '/admin/autocomplete/',
            {
                'term': 'Davis',
                'app_label': 'clients',
                'model_name': 'workeraccount',
                'field_name': 'client',
            },
        )
        self.assertNotContains(ac_response, 'General Only')

    def test_citybuild_documents_hub_uses_panel_checklist(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        Document.objects.create(
            client=self.client_record,
            title='TABE scan',
            doc_type='cb_tabe',
            file=SimpleUploadedFile('tabe.pdf', b'%PDF tabe'),
            uploaded_by='admin',
        )
        url = reverse('admin:clients_client_documents', args=[self.client_record.pk])
        with patch('clients.storage.blob_exists') as blob_exists_mock:
            response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        blob_exists_mock.assert_not_called()
        self.assertContains(response, 'City Build files')
        self.assertContains(response, 'TABE')
        self.assertContains(response, 'Received')
        self.assertContains(response, 'Staff sign-off')

    def test_citybuild_tile_upload_marks_checklist_received(self):
        from clients.citybuild_docs import citybuild_packet_for_client
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        url = reverse('admin:clients_client_documents', args=[self.client_record.pk])
        response = self.django_client.post(
            url,
            {
                'action': 'upload_checklist_item',
                'checklist_source': 'document',
                'doc_type': 'cb_tabe',
                'file': SimpleUploadedFile('tabe.pdf', b'%PDF tabe'),
            },
        )
        self.assertEqual(response.status_code, 302)
        packet = citybuild_packet_for_client(self.client_record)
        tabe_present = any(label == 'TABE' and present for label, present in packet['items'])
        self.assertTrue(tabe_present)
        follow = self.django_client.get(url)
        self.assertContains(follow, 'TABE')
        self.assertContains(follow, 'Received')

    def test_citybuild_confirmation_checkbox_optional(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        url = reverse('admin:clients_client_documents', args=[self.client_record.pk])
        response = self.django_client.post(url, {
            'action': 'save_confirmation',
            'citybuild_confirmed': '1',
        })
        self.assertEqual(response.status_code, 302)
        self.client_record.refresh_from_db()
        self.assertTrue(self.client_record.citybuild_files_confirmed)
        self.assertEqual(self.client_record.citybuild_files_confirmed_by, 'admin')

    def test_case_note_inline_includes_editable_note_date(self):
        from clients.models import CaseNote
        CaseNote.objects.create(
            client=self.client_record,
            staff_member='admin',
            note_type='general',
            content='Retro entry',
            note_date=date(2025, 9, 2),
        )
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'note_date')
        self.assertContains(response, '2025-09-02')

    def test_client_change_with_worker_account_renders_portal_summary(self):
        from clients.models_extensions import WorkerAccount
        WorkerAccount.objects.create(
            client=self.client_record,
            phone='4155551111',
            pin_hash='test',
            is_active=True,
        )
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Worker portal summary')
        self.assertContains(response, 'View time punches')
        self.assertNotContains(response, 'workassignment_set-group')

    def test_client_change_caps_case_note_inline_rows(self):
        from clients.models import CaseNote
        for idx in range(45):
            CaseNote.objects.create(
                client=self.client_record,
                staff_member='admin',
                note_type='general',
                content=f'Note {idx}',
                note_date=date(2025, 1, 1) + timedelta(days=idx),
            )
        url = reverse('admin:clients_client_change', args=[self.client_record.pk])
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'View all 45 case notes')
        self.assertContains(response, 'Only the 40 most recent notes')


class ClientStaffAutoAssignTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.case_manager = User.objects.create_user(
            username='cmaria',
            password='testpass123',
            first_name='Maria',
            last_name='Lopez',
            role='case_manager',
            is_staff=True,
        )
        self.admin_user = User.objects.create_user(
            username='adminrole',
            password='testpass123',
            first_name='Admin',
            last_name='User',
            role='admin',
            is_staff=True,
        )
        self.client_record = Client.objects.create(
            first_name='Assign',
            last_name='Test',
            phone='4155550001',
            email='assign@example.com',
            gender='M',
            training_interest='general',
            status='active',
            staff_name='Original Manager',
        )
        self.api = APIClient()

    def test_admin_save_model_reassigns_on_update(self):
        from django.test import RequestFactory
        from clients.admin import ClientAdmin

        request = RequestFactory().get('/')
        request.user = self.case_manager
        admin = ClientAdmin(Client, AdminSite())
        obj = Client.objects.get(pk=self.client_record.pk)
        admin.save_model(request, obj, form=None, change=True)
        obj.save()
        obj.refresh_from_db()
        self.assertEqual(obj.staff_name, 'Maria Lopez')

    def test_admin_save_model_skips_admin_role(self):
        from django.test import RequestFactory
        from clients.admin import ClientAdmin

        request = RequestFactory().get('/')
        request.user = self.admin_user
        admin = ClientAdmin(Client, AdminSite())
        obj = Client.objects.get(pk=self.client_record.pk)
        admin.save_model(request, obj, form=None, change=True)
        obj.status = 'completed'
        obj.save()
        obj.refresh_from_db()
        self.assertEqual(obj.staff_name, 'Original Manager')

    def test_api_update_reassigns_case_manager(self):
        self.api.force_authenticate(self.case_manager)
        response = self.api.patch(
            f'/api/clients/{self.client_record.pk}/',
            {'status': 'active', 'additional_notes': 'Follow-up call'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.staff_name, 'Maria Lopez')


class ClientOutcomesReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_superuser(
            username='reportadmin',
            password='testpass123',
            email='reports@example.com',
        )
        self.django_client = DjangoTestClient()
        self.django_client.force_login(self.staff)
        old = Client.objects.create(
            first_name='Old',
            last_name='Client',
            phone='4155551001',
            gender='M',
            training_interest='general',
            status='active',
        )
        old.created_at = timezone.now() - timedelta(days=400)
        old.save(update_fields=['created_at'])

    def test_outcomes_without_created_range_includes_all_clients(self):
        Client.objects.create(
            first_name='New',
            last_name='Client',
            phone='4155551002',
            gender='M',
            training_interest='general',
            status='active',
        )
        url = reverse('client-outcomes-report-csv')
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        rows = [line for line in body.strip().split('\n') if line]
        self.assertEqual(len(rows), Client.objects.count() + 1)

    def test_outcomes_package_zip_downloads(self):
        url = reverse('client-outcomes-package')
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/zip')


class CityBuildMissingDocsReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_superuser(
            username='cbreport',
            password='testpass123',
            email='cbreport@example.com',
        )
        self.django_client = DjangoTestClient()
        self.django_client.force_login(self.staff)
        self.citybuild_client = Client.objects.create(
            first_name='Build',
            last_name='Candidate',
            phone='4155552001',
            gender='M',
            training_interest='citybuild',
            status='active',
            staff_name='Maria',
        )
        Client.objects.create(
            first_name='General',
            last_name='Client',
            phone='4155552002',
            gender='M',
            training_interest='general',
            status='active',
        )
        Client.objects.create(
            first_name='Capsa',
            last_name='Only',
            phone='4155552003',
            gender='M',
            training_interest='capsa',
            status='active',
        )
        from clients.models import Document
        Document.objects.create(
            client=self.citybuild_client,
            title='TABE',
            doc_type='cb_tabe',
            file=SimpleUploadedFile('tabe.pdf', b'%PDF'),
            uploaded_by='admin',
        )

    def test_citybuild_missing_docs_csv_lists_only_citybuild_clients(self):
        url = reverse('citybuild-missing-docs-report-csv')
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        rows = [line for line in body.strip().split('\n') if line]
        self.assertEqual(len(rows), 2)
        self.assertIn('Build Candidate', body)
        self.assertIn('TABE', body)
        self.assertNotIn('General Client', body)
        self.assertNotIn('Capsa Only', body)

    def test_citybuild_missing_docs_incomplete_only_skips_complete_packets(self):
        from clients.citybuild_docs import CITYBUILD_CHECKLIST_ITEMS
        from clients.models import Document
        for _panel, code, _label, source in CITYBUILD_CHECKLIST_ITEMS:
            if source == 'document' and code:
                Document.objects.create(
                    client=self.citybuild_client,
                    title=code,
                    doc_type=code,
                    file=SimpleUploadedFile(f'{code}.pdf', b'%PDF'),
                    uploaded_by='admin',
                )
        self.citybuild_client.resume = SimpleUploadedFile('resume.pdf', b'%PDF')
        self.citybuild_client.save()
        from clients.models import CaseNote
        CaseNote.objects.create(
            client=self.citybuild_client,
            staff_member='Maria',
            note_type='general',
            content='Intake note',
        )
        url = reverse('citybuild-missing-docs-report-csv') + '?only_incomplete=1'
        response = self.django_client.get(url)
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        rows = [line for line in body.strip().split('\n') if line]
        self.assertEqual(len(rows), 1)


class StaffSpaApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='case_mgr',
            password='staffpass123',
            email='cm@example.com',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='Maria',
            last_name='Lopez',
            phone='4155559090',
            gender='F',
            training_interest='general',
            status='active',
        )
        self.http = DjangoTestClient()

    def test_staff_login_and_client_search(self):
        login_resp = self.http.post(
            '/api/staff/login/',
            data={'username': 'case_mgr', 'password': 'staffpass123'},
            content_type='application/json',
        )
        self.assertEqual(login_resp.status_code, 200)

        list_resp = self.http.get('/api/staff/clients/?q=Lopez')
        self.assertEqual(list_resp.status_code, 200)
        payload = list_resp.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]['full_name'], 'Maria Lopez')

    @override_settings(SSN_ACTIVE_KEY_ID='v1', SSN_ENCRYPTION_KEYS={})
    def test_staff_can_patch_client_info_when_ssn_is_on_file_and_keys_are_missing(self):
        self.client_record.ssn = '123-45-6789'
        self.client_record.save()
        self.http.login(username='case_mgr', password='staffpass123')

        response = self.http.patch(
            f'/api/staff/clients/{self.client_record.pk}/',
            data={
                'first_name': 'Maria',
                'last_name': 'Lopez',
                'phone': '4155559090',
                'status': 'active',
                'training_interest': 'citybuild',
            },
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.training_interest, 'citybuild')
        self.assertEqual(self.client_record.ssn, '123-45-6789')

    def test_staff_can_set_citybuild_stage_including_file_submission(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.save(update_fields=['training_interest'])
        self.http.login(username='case_mgr', password='staffpass123')

        response = self.http.patch(
            f'/api/staff/clients/{self.client_record.pk}/',
            data={
                'first_name': 'Maria',
                'last_name': 'Lopez',
                'phone': '4155559090',
                'status': 'active',
                'training_interest': 'citybuild',
                'citybuild_stage': 'in_the_running',
            },
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload['citybuild_stage'], 'in_the_running')
        self.assertIn('file submission', payload['citybuild_stage_display'].lower())
        self.assertIn('citybuild_packet', payload)
        self.assertNotIn('drug_test_result', payload)
        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.citybuild_stage, 'in_the_running')

    def test_staff_can_filter_citybuild_clients_by_cba_stage(self):
        self.client_record.training_interest = 'citybuild'
        self.client_record.citybuild_stage = 'arrived'
        self.client_record.save(update_fields=['training_interest', 'citybuild_stage'])
        other = Client.objects.create(
            first_name='Sam',
            last_name='Wait',
            phone='4155559091',
            gender='M',
            training_interest='citybuild',
            citybuild_stage='waitlisted',
        )
        self.http.login(username='case_mgr', password='staffpass123')

        response = self.http.get('/api/staff/clients/?program=citybuild&stage=arrived')
        self.assertEqual(response.status_code, 200)
        names = [row['full_name'] for row in response.json()]
        self.assertEqual(names, ['Maria Lopez'])
        self.assertNotIn(other.full_name, names)

    def test_staff_quick_case_note(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.post(
            f'/api/staff/clients/{self.client_record.pk}/notes/',
            data={
                'note_date': '2026-05-28',
                'note_type': 'general',
                'content': 'Visited today for intake follow-up.',
            },
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.client_record.case_notes.count(), 1)

    def test_staff_password_reset_always_acknowledges(self):
        response = self.http.post(
            '/api/staff/password-reset/',
            data={'email': 'nobody@example.com'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('message', response.json())

    def test_staff_profile_saves_accent_color(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            '/api/staff/profile/',
            data={'accent_color': '#166534'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['user']['accent_color'], '#166534')
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.accent_color, '#166534')

        session = self.http.get('/api/staff/session/')
        self.assertEqual(session.json()['user']['accent_color'], '#166534')

    def test_staff_profile_rejects_invalid_accent_color(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            '/api/staff/profile/',
            data={'accent_color': 'red'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.accent_color, '')

    def test_staff_profile_saves_collapsed_dashboard_cards(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            '/api/staff/profile/',
            data={'dashboard_collapsed': ['usage', 'tickets']},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['user']['dashboard_collapsed'], ['usage', 'tickets'])
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.dashboard_collapsed, ['usage', 'tickets'])

    def test_staff_profile_saves_dashboard_order(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            '/api/staff/profile/',
            data={'dashboard_order': ['tickets', 'usage', 'documents']},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()['user']['dashboard_order'],
            ['tickets', 'usage', 'documents'],
        )
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.dashboard_order, ['tickets', 'usage', 'documents'])

    def test_staff_profile_rejects_unknown_dashboard_order_ids(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            '/api/staff/profile/',
            data={'dashboard_order': ['usage', 'not-a-card']},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.staff.refresh_from_db()
        self.assertEqual(self.staff.dashboard_order, [])

    def test_client_list_filters_by_program_and_stage(self):
        Client.objects.create(
            first_name='Pit',
            last_name='Applicant',
            phone='4155551111',
            gender='M',
            training_interest='pit_stop',
            pit_stop_stage=Client.PIT_STOP_STAGE_APPLICANT,
        )
        Client.objects.create(
            first_name='Pit',
            last_name='Worker',
            phone='4155552222',
            gender='M',
            training_interest='pit_stop',
            pit_stop_stage=Client.PIT_STOP_STAGE_WORKER,
        )
        self.http.login(username='case_mgr', password='staffpass123')

        program_resp = self.http.get('/api/staff/clients/?program=pit_stop')
        self.assertEqual(program_resp.status_code, 200)
        self.assertEqual(len(program_resp.json()), 2)

        stage_resp = self.http.get('/api/staff/clients/?program=pit_stop&stage=applicant')
        self.assertEqual(stage_resp.status_code, 200)
        stage_payload = stage_resp.json()
        self.assertEqual(len(stage_payload), 1)
        self.assertEqual(stage_payload[0]['full_name'], 'Pit Applicant')

    def test_guard_card_is_a_valid_program(self):
        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.patch(
            f'/api/staff/clients/{self.client_record.pk}/',
            data={'training_interest': 'guard_card'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()['training_interest_display'],
            'Security Guard Card Training',
        )

    def test_dashboard_surfaces_only_new_pitstop_applications(self):
        new_client = Client.objects.create(
            first_name='New',
            last_name='Candidate',
            phone='6285551212',
            gender='F',
            dob=date(1999, 4, 2),
            training_interest='pit_stop',
        )
        reviewed_client = Client.objects.create(
            first_name='Reviewed',
            last_name='Candidate',
            phone='4155551313',
            gender='M',
            dob=date(1989, 4, 2),
            training_interest='pit_stop',
        )
        PitStopApplication.objects.create(
            client=new_client,
            position_applied_for='Pit Stop Attendant',
        )
        PitStopApplication.objects.create(
            client=reviewed_client,
            position_applied_for='Pit Stop Attendant',
            review_status=PitStopApplication.REVIEW_INTERVIEWED,
        )
        self.http.login(username='case_mgr', password='staffpass123')

        response = self.http.get('/api/staff/dashboard/new-pitstop-applications/')

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['total_new'], 1)
        self.assertEqual([row['full_name'] for row in body['results']], ['New Candidate'])
        self.assertEqual(body['results'][0]['area_code'], '628')

    def test_dashboard_surfaces_citybuild_interest_not_cba_enrolled(self):
        interested = Client.objects.create(
            first_name='Amina',
            last_name='Interest',
            phone='4155551414',
            gender='F',
            training_interest='citybuild',
            citybuild_stage=Client.CITYBUILD_STAGE_GENERAL_INTEREST,
            staff_name='Jordan',
            status='active',
        )
        Client.objects.create(
            first_name='CBA',
            last_name='Enrolled',
            phone='4155551515',
            gender='M',
            training_interest='citybuild',
            citybuild_stage=Client.CITYBUILD_STAGE_ENROLLED,
            status='active',
        )
        Client.objects.create(
            first_name='Dropped',
            last_name='Applicant',
            phone='4155551616',
            gender='F',
            training_interest='citybuild',
            citybuild_stage=Client.CITYBUILD_STAGE_DROPPED,
            status='inactive',
        )
        template = ClassTemplate.objects.create(
            name='City Build Info Session',
            program='citybuild',
            category='orientation',
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        session = ClassSession.objects.create(
            template=template,
            session_date=timezone.localdate() + timedelta(days=5),
            start_time=time(10, 0),
            end_time=time(11, 0),
            capacity=20,
        )
        ClassEnrollment.objects.create(session=session, client=interested)

        self.http.login(username='case_mgr', password='staffpass123')
        response = self.http.get('/api/staff/dashboard/citybuild-interest/')

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['total_interest'], 1)
        self.assertEqual([row['full_name'] for row in body['results']], ['Amina Interest'])
        self.assertEqual(body['results'][0]['status_display'], 'Active')
        self.assertEqual(body['results'][0]['citybuild_stage'], 'general_interest')
        self.assertEqual(body['results'][0]['staff_name'], 'Jordan')
        self.assertEqual(body['results'][0]['area_code'], '415')
        self.assertEqual(body['results'][0]['info_session']['name'], 'City Build Info Session')

    def test_client_detail_includes_pitstop_application_summary(self):
        self.client_record.training_interest = 'pit_stop'
        self.client_record.dob = date(1990, 6, 4)
        self.client_record.save(update_fields=['training_interest', 'dob'])
        PitStopApplication.objects.create(
            client=self.client_record,
            position_applied_for='Pit Stop Attendant',
            review_status=PitStopApplication.REVIEW_MAYBE,
            review_notes='Strong interview; check schedule.',
            weekly_schedule={'Monday': ['7-4']},
        )
        self.http.login(username='case_mgr', password='staffpass123')

        response = self.http.get(f'/api/staff/clients/{self.client_record.pk}/')

        self.assertEqual(response.status_code, 200)
        app = response.json()['pit_stop_application']
        self.assertEqual(app['review_status'], PitStopApplication.REVIEW_MAYBE)
        self.assertEqual(app['review_notes'], 'Strong interview; check schedule.')
        self.assertEqual(app['available_days'], ['Monday'])


class StaffPitStopPromoteTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='pit_mgr',
            password='staffpass123',
            email='pit@example.com',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='Andre',
            last_name='Diaz',
            phone='4155553434',
            gender='M',
            training_interest='pit_stop',
            pit_stop_stage=Client.PIT_STOP_STAGE_ACTIVE_PARTICIPANT,
        )
        self.http = DjangoTestClient()
        self.url = f'/api/staff/clients/{self.client_record.pk}/pitstop/promote/'

    def test_promote_creates_worker_account_and_sets_stage(self):
        self.http.login(username='pit_mgr', password='staffpass123')
        response = self.http.post(self.url, content_type='application/json')
        self.assertEqual(response.status_code, 201)

        account = WorkerAccount.objects.get(client=self.client_record)
        self.assertEqual(account.phone, '4155553434')
        self.assertTrue(account.is_active)
        self.assertTrue(account.check_pin('3434'))

        self.client_record.refresh_from_db()
        self.assertEqual(self.client_record.pit_stop_stage, Client.PIT_STOP_STAGE_WORKER)
        self.assertTrue(response.json()['client']['worker_portal']['portal_access'])

    def test_promote_twice_is_rejected(self):
        self.http.login(username='pit_mgr', password='staffpass123')
        self.http.post(self.url, content_type='application/json')
        second = self.http.post(self.url, content_type='application/json')
        self.assertEqual(second.status_code, 400)
        self.assertEqual(WorkerAccount.objects.filter(client=self.client_record).count(), 1)

    def test_promote_without_usable_phone_fails(self):
        Client.objects.filter(pk=self.client_record.pk).update(phone='555')
        self.http.login(username='pit_mgr', password='staffpass123')
        response = self.http.post(self.url, content_type='application/json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('phone', response.json()['error'].lower())
        self.assertFalse(WorkerAccount.objects.filter(client=self.client_record).exists())

    def test_promote_requires_staff(self):
        User = get_user_model()
        # 'volunteer' is the one role StaffUser.save() does not promote to is_staff.
        User.objects.create_user(
            username='outsider',
            password='outsider123',
            email='outsider@example.com',
            role='volunteer',
            is_staff=False,
        )
        self.http.login(username='outsider', password='outsider123')
        response = self.http.post(self.url, content_type='application/json')
        self.assertIn(response.status_code, (401, 403))
        self.assertFalse(WorkerAccount.objects.filter(client=self.client_record).exists())


@override_settings(
    AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
    AZURE_COMMUNICATION_SMS_FROM='+15555550123',
    SMS_CLASS_CONFIRMATION_ENABLED=True,
)
class ClassConfirmationSmsTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='class_mgr',
            password='staffpass123',
            email='classes@example.com',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='Marco',
            last_name='Reyes',
            phone='4155557788',
            gender='M',
            training_interest='general',
        )
        self.template = ClassTemplate.objects.create(
            name='Job Readiness Training',
            category='job_readiness',
            location='3120 Mission St',
            start_time=time(9, 0),
            end_time=time(12, 0),
        )
        self.session = ClassSession.objects.create(
            template=self.template,
            session_date=timezone.localdate() + timedelta(days=7),
            start_time=time(9, 0),
            end_time=time(12, 0),
            location='3120 Mission St',
            capacity=20,
        )
        self.http = DjangoTestClient()
        self.http.login(username='class_mgr', password='staffpass123')
        self.url = f'/api/staff/classes/{self.session.pk}/enroll/'

    @staticmethod
    def _sent_result():
        class SmsResult:
            successful = True
            message_id = 'msg-class-1'
            http_status_code = 202
            error_message = None

        return [SmsResult()]

    @patch('clients.notifications._sms_client')
    def test_enrolling_texts_the_client_the_date_and_time(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = self._sent_result()

        response = self.http.post(
            self.url,
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['text_outcome'], 'sent')

        log = ClientTextMessage.objects.get(client=self.client_record)
        self.assertEqual(log.purpose, ClientTextMessage.PURPOSE_CLASS_CONFIRMATION)
        self.assertEqual(log.status, ClientTextMessage.STATUS_SENT)
        self.assertEqual(log.to_phone, '+14155557788')
        self.assertIn('Job Readiness Training', log.body)
        self.assertIn('9:00 AM', log.body)
        self.assertIn('3120 Mission St', log.body)
        self.assertIn('Marco', log.body)

    @patch('clients.notifications._sms_client')
    def test_no_text_when_feature_is_off(self, sms_client_mock):
        with override_settings(SMS_CLASS_CONFIRMATION_ENABLED=False):
            response = self.http.post(
                self.url,
                data={'client_id': self.client_record.pk},
                content_type='application/json',
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['text_outcome'], 'disabled')
        sms_client_mock.assert_not_called()
        self.assertFalse(ClientTextMessage.objects.exists())

    @patch('clients.notifications._sms_client')
    def test_no_text_for_a_class_that_already_happened(self, sms_client_mock):
        past = ClassSession.objects.create(
            template=self.template,
            session_date=timezone.localdate() - timedelta(days=3),
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=20,
        )
        response = self.http.post(
            f'/api/staff/classes/{past.pk}/enroll/',
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['text_outcome'], 'skipped')
        sms_client_mock.assert_not_called()

    @patch('clients.notifications._sms_client')
    def test_reenrolling_does_not_text_twice(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = self._sent_result()

        self.http.post(
            self.url,
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.http.post(
            f'/api/staff/classes/{self.session.pk}/unenroll/',
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        again = self.http.post(
            self.url,
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )

        self.assertEqual(again.status_code, 201)
        self.assertEqual(
            ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CLASS_CONFIRMATION).count(),
            1,
        )
        self.assertEqual(
            ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE).count(),
            1,
        )
        self.assertEqual(sms_client_mock.return_value.send.call_count, 2)

    @patch('clients.notifications._sms_client')
    def test_enrollment_still_succeeds_when_sms_provider_fails(self, sms_client_mock):
        sms_client_mock.side_effect = RuntimeError('Azure unreachable')

        response = self.http.post(
            self.url,
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['text_outcome'], 'failed')
        self.assertTrue(response.json()['text_warning'])
        self.assertTrue(
            ClassEnrollment.objects.filter(
                session=self.session, client=self.client_record, status='registered'
            ).exists()
        )

    def _preview(self, session=None, client_record=None):
        session = session or self.session
        client_record = client_record or self.client_record
        return self.http.get(
            f'/api/staff/classes/{session.pk}/text-preview/',
            data={'client_id': client_record.pk},
        )

    @patch('clients.notifications._sms_client')
    def test_preview_shows_the_message_before_staff_press_add(self, sms_client_mock):
        response = self._preview()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body['will_send'])
        self.assertEqual(body['to_phone'], '4155557788')
        self.assertIn('Job Readiness Training', body['body'])
        self.assertIn('9:00 AM', body['body'])
        sms_client_mock.assert_not_called()
        self.assertFalse(ClientTextMessage.objects.exists())

    def test_preview_is_the_same_wording_that_gets_sent(self):
        preview_body = self._preview().json()['body']
        with patch('clients.notifications._sms_client') as sms_client_mock:
            sms_client_mock.return_value.send.return_value = self._sent_result()
            self.http.post(
                self.url,
                data={'client_id': self.client_record.pk},
                content_type='application/json',
            )
        self.assertEqual(ClientTextMessage.objects.get().body, preview_body)

    def test_preview_warns_staff_when_texting_is_turned_off(self):
        with override_settings(SMS_CLASS_CONFIRMATION_ENABLED=False):
            body = self._preview().json()
        self.assertFalse(body['will_send'])
        self.assertIn('turned off', body['reason'])

    def test_preview_warns_staff_when_there_is_no_phone_number(self):
        no_phone = Client.objects.create(first_name='Ana', last_name='Silva', phone='', gender='F')
        body = self._preview(client_record=no_phone).json()
        self.assertFalse(body['will_send'])
        self.assertIn('No phone number', body['reason'])

    def test_preview_requires_staff(self):
        anon = DjangoTestClient()
        response = anon.get(
            f'/api/staff/classes/{self.session.pk}/text-preview/',
            data={'client_id': self.client_record.pk},
        )
        self.assertIn(response.status_code, (401, 403))

    def test_signup_text_includes_the_mission_hall_phone(self):
        body = self._preview().json()['body']
        self.assertIn('(415) 626-1919', body)
        self.assertNotIn('Reply YES', body)
        self.assertIn('change this', body)

    def _enroll(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = self._sent_result()
        response = self.http.post(
            self.url,
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        return ClassEnrollment.objects.get(session=self.session, client=self.client_record)

    @patch('clients.notifications._sms_client')
    def test_editing_a_class_texts_people_on_the_roster(self, sms_client_mock):
        self._enroll(sms_client_mock)
        new_date = (timezone.localdate() + timedelta(days=10)).isoformat()
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({
                'session_date': new_date,
                'start_time': '10:30:00',
                'location': '169 11th St',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Texted 1 client', response.json()['message'])
        update = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE)
        self.assertIn('has changed', update.body)
        self.assertIn('169 11th St', update.body)
        self.assertIn('10:30 AM', update.body)
        self.assertIn('(415) 626-1919', update.body)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    @patch('clients.notifications._sms_client')
    def test_editing_a_class_emails_the_roster_and_shows_on_the_profile(self, sms_client_mock):
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.core import mail
        from django.test import RequestFactory

        from clients.admin import ClassSessionAdmin

        self.client_record.email = 'marco@example.com'
        self.client_record.save(update_fields=['email'])
        self._enroll(sms_client_mock)
        mail.outbox.clear()
        new_date = (timezone.localdate() + timedelta(days=12)).isoformat()
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({'session_date': new_date, 'location': '169 11th St'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('Emailed 1 client', response.json()['message'])
        self.assertIn('Texted 1 client', response.json()['message'])
        client_mail = [item for item in mail.outbox if 'marco@example.com' in item.to]
        self.assertEqual(len(client_mail), 1)
        self.assertIn('has changed', client_mail[0].body)
        self.assertIn('169 11th St', client_mail[0].body)
        log = ClientEmailMessage.objects.get(client=self.client_record, purpose='class_update')
        self.assertEqual(log.status, ClientEmailMessage.STATUS_SENT)
        self.assertEqual(log.to_email, 'marco@example.com')

        comms = self.http.get(f'/api/staff/clients/{self.client_record.pk}/communications/')
        self.assertEqual(comms.status_code, 200)
        channels = {row['channel'] for row in comms.json()['results']}
        self.assertIn('text', channels)
        self.assertIn('email', channels)
        email_row = next(row for row in comms.json()['results'] if row['channel'] == 'email')
        self.assertEqual(email_row['address'], 'marco@example.com')
        self.assertIn('has changed', email_row['body'])

        roster = self.http.get(f'/api/staff/classes/templates/{self.template.pk}/sessions/')
        self.assertEqual(roster.status_code, 200)
        listed = roster.json()['results'][0]['roster']
        self.assertEqual(listed[0]['email'], 'marco@example.com')

        self.session.refresh_from_db()
        self.session.location = 'Front room'
        request = RequestFactory().post('/admin/clients/classsession/')
        request.user = self.staff
        request.session = {}
        request._messages = FallbackStorage(request)
        ClassSessionAdmin(ClassSession, AdminSite()).save_model(request, self.session, form=None, change=True)
        self.assertEqual(
            ClientEmailMessage.objects.filter(client=self.client_record, purpose='class_update').count(),
            2,
        )

    @patch('clients.notifications._sms_client')
    def test_cancelling_a_class_texts_people_on_the_roster(self, sms_client_mock):
        self._enroll(sms_client_mock)
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({'status': 'cancelled'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        update = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE)
        self.assertIn('cancelled', update.body)
        self.assertIn('(415) 626-1919', update.body)

    @patch('clients.notifications._sms_client')
    def test_facilitator_only_edit_does_not_text(self, sms_client_mock):
        self._enroll(sms_client_mock)
        sms_client_mock.return_value.send.reset_mock()
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({'facilitator': 'Jordan'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['message'], 'Session updated.')
        sms_client_mock.return_value.send.assert_not_called()
        self.assertFalse(ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE).exists())

    @patch('clients.notifications._sms_client')
    def test_removing_someone_texts_them_about_a_new_date(self, sms_client_mock):
        self._enroll(sms_client_mock)
        response = self.http.post(
            f'/api/staff/classes/{self.session.pk}/unenroll/',
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('texted', response.json()['message'].lower())
        update = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE)
        self.assertIn('no longer signed up', update.body)
        self.assertIn('working on a new schedule date', update.body)
        self.assertIn('(415) 626-1919', update.body)
        self.assertIn('come in', update.body)

    @patch('clients.notifications._sms_client')
    def test_class_change_is_silent_when_texting_is_off(self, sms_client_mock):
        self._enroll(sms_client_mock)
        with override_settings(SMS_CLASS_CONFIRMATION_ENABLED=False):
            response = self.http.patch(
                f'/api/staff/classes/sessions/{self.session.pk}/',
                data=json.dumps({'status': 'cancelled'}),
                content_type='application/json',
            )
        self.assertEqual(response.status_code, 200)
        self.assertIn('Session updated.', response.json()['message'])
        self.assertIn('Emailed 1 staff member', response.json()['message'])
        self.assertFalse(ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE).exists())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    @patch('clients.notifications._sms_client')
    def test_editing_the_class_updates_matching_dates_texts_clients_and_emails_staff(self, sms_client_mock):
        from django.core import mail

        self._enroll(sms_client_mock)
        custom = ClassSession.objects.create(
            template=self.template,
            session_date=self.session.session_date + timedelta(days=1),
            start_time=time(14, 0),
            end_time=time(16, 0),
            location='Other room',
            capacity=20,
        )
        response = self.http.patch(
            f'/api/staff/classes/templates/{self.template.pk}/',
            data=json.dumps({
                'start_time': '10:00',
                'end_time': '12:00',
                'location': '169 11th St',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('Texted 1 client', response.json()['message'])
        self.assertIn('Emailed 1 staff member', response.json()['message'])
        self.session.refresh_from_db()
        custom.refresh_from_db()
        self.assertEqual(self.session.start_time, time(10, 0))
        self.assertEqual(self.session.location, '169 11th St')
        self.assertEqual(custom.start_time, time(14, 0))
        self.assertEqual(custom.location, 'Other room')
        update = ClientTextMessage.objects.filter(
            purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE
        ).latest('pk')
        self.assertIn('has changed', update.body)
        self.assertIn('10:00 AM', update.body)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['classes@example.com'])
        self.assertIn('correct', mail.outbox[0].body.lower())
        self.assertIn('169 11th St', mail.outbox[0].body)
        self.assertIn('Other room', mail.outbox[0].body)

    @patch('clients.notifications._sms_client')
    def test_saving_class_notes_does_not_text_or_email(self, sms_client_mock):
        self._enroll(sms_client_mock)
        sms_client_mock.return_value.send.reset_mock()
        response = self.http.patch(
            f'/api/staff/classes/templates/{self.template.pk}/',
            data=json.dumps({'description': 'Bring a pen.'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['message'], f'Updated "{self.template.name}".')
        sms_client_mock.return_value.send.assert_not_called()
        self.assertFalse(
            ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE).exists()
        )

    def test_calendar_month_returns_only_that_month(self):
        outside = ClassSession.objects.create(
            template=self.template,
            session_date=self.session.session_date + timedelta(days=40),
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=20,
        )
        month = self.session.session_date.strftime('%Y-%m')
        response = self.http.get(f'/api/staff/classes/upcoming/?month={month}')
        self.assertEqual(response.status_code, 200)
        ids = [row['id'] for row in response.json()['results']]
        self.assertIn(self.session.pk, ids)
        self.assertNotIn(outside.pk, ids)
        bad = self.http.get('/api/staff/classes/upcoming/?month=nope')
        self.assertEqual(bad.status_code, 400)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_review_email_asks_staff_to_check_class_information(self):
        from django.core import mail

        response = self.http.post('/api/staff/classes/review-email/', content_type='application/json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('Emailed 1 staff member', response.json()['message'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('correct', mail.outbox[0].body.lower())
        self.assertIn('Job Readiness Training', mail.outbox[0].body)
        self.assertIn('/#/classes', mail.outbox[0].body)


@override_settings(
    AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
    AZURE_COMMUNICATION_SMS_FROM='+15555550123',
    SMS_CLASS_CONFIRMATION_ENABLED=True,
    SMS_INBOUND_WEBHOOK_SECRET='inbound-secret',
    SMS_APPEND_COMPLIANCE_FOOTER=False,
)
class ClassRosterControlTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='roster_mgr',
            password='staffpass123',
            email='roster@example.com',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='Marco',
            last_name='Reyes',
            phone='4155557788',
            email='marco@example.com',
            gender='M',
            training_interest='general',
        )
        self.template = ClassTemplate.objects.create(
            name='Job Readiness Training',
            category='job_readiness',
            location='3120 Mission St',
            start_time=time(9, 0),
            end_time=time(12, 0),
        )
        self.session = ClassSession.objects.create(
            template=self.template,
            session_date=timezone.localdate() + timedelta(days=7),
            start_time=time(9, 0),
            end_time=time(12, 0),
            location='3120 Mission St',
            capacity=20,
        )
        self.http = DjangoTestClient()
        self.http.login(username='roster_mgr', password='staffpass123')

    @staticmethod
    def _sent_result():
        class SmsResult:
            successful = True
            message_id = 'msg-roster-1'
            http_status_code = 202
            error_message = None

        return [SmsResult()]

    def _enroll(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = self._sent_result()
        response = self.http.post(
            f'/api/staff/classes/{self.session.pk}/enroll/',
            data={'client_id': self.client_record.pk},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201)
        return ClassEnrollment.objects.get(session=self.session, client=self.client_record)

    def test_roster_includes_confirm_fields(self):
        ClassEnrollment.objects.create(session=self.session, client=self.client_record)
        response = self.http.get(f'/api/staff/classes/{self.session.pk}/roster/')
        self.assertEqual(response.status_code, 200)
        row = response.json()['roster'][0]
        self.assertEqual(row['last_name'], 'Reyes')
        self.assertEqual(row['first_name'], 'Marco')
        self.assertEqual(row['phone'], '4155557788')
        self.assertEqual(row['email'], 'marco@example.com')
        self.assertFalse(row['confirmed'])

    def test_signin_csv_has_blank_signature_columns(self):
        ClassEnrollment.objects.create(session=self.session, client=self.client_record)
        response = self.http.get(f'/api/staff/classes/{self.session.pk}/roster.csv')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/csv', response['Content-Type'])
        body = response.content.decode('utf-8-sig')
        self.assertIn('FN,LN,Phone,Email,Sign in,Sign out', body)
        self.assertIn('Marco,Reyes,415-555-7788,marco@example.com', body)

    def test_print_roster_is_the_paper_sign_in_sheet(self):
        ClassEnrollment.objects.create(session=self.session, client=self.client_record)
        response = self.http.get(f'/api/staff/classes/{self.session.pk}/roster/print/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/html', response['Content-Type'])
        body = response.content.decode()
        self.assertIn('Sign in Sheet', body)
        self.assertIn('>FN<', body)
        self.assertIn('>LN<', body)
        self.assertIn('>Phone<', body)
        self.assertIn('>Email<', body)
        self.assertIn('>Sign in<', body)
        self.assertIn('>Sign out<', body)
        self.assertNotIn('Need Sponsorship', body)
        self.assertIn('>Marco<', body)
        self.assertIn('>Reyes<', body)
        self.assertIn('415-555-7788', body)
        self.assertIn('marco@example.com', body)
        self.assertGreaterEqual(body.count('<tr>'), 28)

    def test_admin_can_print_sheet_and_mark_roster_attended(self):
        from django.contrib.admin.sites import AdminSite
        from django.contrib.messages.storage.fallback import FallbackStorage
        from django.test import RequestFactory

        from clients.admin import ClassSessionAdmin

        enrollment = ClassEnrollment.objects.create(session=self.session, client=self.client_record)
        admin = ClassSessionAdmin(ClassSession, AdminSite())
        request = RequestFactory().get('/admin/clients/classsession/')
        request.user = self.staff
        request.session = {}
        request._messages = FallbackStorage(request)
        printed = admin.print_signin_sheet_action(
            request,
            ClassSession.objects.filter(pk=self.session.pk),
        )
        self.assertEqual(printed.status_code, 200)
        self.assertIn(b'Sign in Sheet', printed.content)
        admin.mark_roster_attended_action(
            request,
            ClassSession.objects.filter(pk=self.session.pk),
        )
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.status, 'attended')

    @patch('clients.notifications._sms_client')
    def test_rescheduling_clears_yes_confirmations(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = self._sent_result()
        enrollment = ClassEnrollment.objects.create(
            session=self.session,
            client=self.client_record,
            confirmed_at=timezone.now(),
        )
        new_date = (timezone.localdate() + timedelta(days=11)).isoformat()
        response = self.http.patch(
            f'/api/staff/classes/sessions/{self.session.pk}/',
            data=json.dumps({'session_date': new_date}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        enrollment.refresh_from_db()
        self.assertIsNone(enrollment.confirmed_at)

    @patch('clients.notifications._sms_client')
    def test_deleting_a_date_texts_the_roster_then_removes_it(self, sms_client_mock):
        self._enroll(sms_client_mock)
        response = self.http.delete(f'/api/staff/classes/sessions/{self.session.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Deleted', response.json()['message'])
        self.assertIn('Texted', response.json()['message'])
        self.assertFalse(ClassSession.objects.filter(pk=self.session.pk).exists())
        update = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE)
        self.assertIn('cancelled', update.body)

    @patch('clients.notifications._sms_client')
    def test_deleting_a_class_texts_upcoming_rosters(self, sms_client_mock):
        self._enroll(sms_client_mock)
        response = self.http.delete(f'/api/staff/classes/templates/{self.template.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertFalse(ClassTemplate.objects.filter(pk=self.template.pk).exists())
        update = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE)
        self.assertIn('cancelled', update.body)

    @patch('clients.notifications._sms_client')
    def test_yes_reply_is_saved_and_does_not_change_the_class(self, sms_client_mock):
        enrollment = self._enroll(sms_client_mock)
        self.assertIsNone(enrollment.confirmed_at)

        inbound = DjangoTestClient()
        response = inbound.post(
            '/api/sms/inbound/?token=inbound-secret',
            data=json.dumps({
                'eventType': 'Microsoft.Communication.SMSReceived',
                'id': 'acs-msg-1',
                'data': {
                    'messageId': 'acs-msg-1',
                    'from': '+14155557788',
                    'to': '+15555550123',
                    'message': 'YES',
                },
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()['results'][0]['confirmed'])

        enrollment.refresh_from_db()
        self.assertIsNone(enrollment.confirmed_at)
        inbound_log = ClientTextMessage.objects.get(
            direction=ClientTextMessage.DIRECTION_INBOUND,
            provider_message_id='acs-msg-1',
        )
        self.assertEqual(inbound_log.body, 'YES')
        self.assertFalse(
            ClientTextMessage.objects.filter(
                purpose=ClientTextMessage.PURPOSE_CLASS_CONFIRMATION,
                direction=ClientTextMessage.DIRECTION_OUTBOUND,
                dedupe_key=f'class-yes-ack:{enrollment.pk}',
            ).exists()
        )

    def test_event_grid_subscription_validation(self):
        inbound = DjangoTestClient()
        response = inbound.post(
            '/api/sms/inbound/?token=inbound-secret',
            data=json.dumps([{
                'eventType': 'Microsoft.EventGrid.SubscriptionValidationEvent',
                'data': {'validationCode': 'abc-123'},
            }]),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['validationResponse'], 'abc-123')

    def test_inbound_webhook_rejects_a_bad_token(self):
        inbound = DjangoTestClient()
        response = inbound.post(
            '/api/sms/inbound/?token=wrong',
            data=json.dumps({'from': '+14155557788', 'message': 'YES'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class PublicClientRegistrationTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.api = APIClient()

    def _registration_payload(self):
        return {
            'first_name': 'Public',
            'last_name': 'Applicant',
            'phone': '4155559090',
            'gender': 'M',
            'training_interest': 'capsa',
            'sf_resident': 'yes',
            'neighborhood': 'mission',
            'demographic_info': 'other',
            'language': 'en',
            'highest_degree': 'hs',
            'employment_status': 'unemployed',
            'referral_source': 'walk_in',
        }

    def test_public_registration_without_id_succeeds(self):
        response = self.api.post('/api/clients/', self._registration_payload(), format='multipart')
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertFalse(client.documents.filter(doc_type='id').exists())

    def test_public_registration_accepts_json(self):
        """The signup form posts JSON now that it no longer uploads files."""
        response = self.api.post('/api/clients/', self._registration_payload(), format='json')
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.first_name, 'Public')
        self.assertFalse(client.documents.exists())

    def test_public_registration_accepts_optional_government_id(self):
        response = self.api.post(
            '/api/clients/',
            {
                **self._registration_payload(),
                'doc_id': SimpleUploadedFile('license.jpg', b'fakejpeg', content_type='image/jpeg'),
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertTrue(client.documents.filter(doc_type='id').exists())

    def test_registration_keeps_a_typed_in_area_for_someone_outside_sf(self):
        response = self.api.post(
            '/api/clients/',
            {
                **self._registration_payload(),
                'sf_resident': 'no',
                'neighborhood': 'outside_sf',
                'neighborhood_other': 'Daly City',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.neighborhood, 'outside_sf')
        self.assertEqual(client.neighborhood_other, 'Daly City')

    def test_public_upcoming_classes_lists_only_that_program(self):
        citybuild = ClassTemplate.objects.create(
            name='City Build Orientation',
            program='citybuild',
            category='orientation',
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        general = ClassTemplate.objects.create(
            name='General Orientation',
            program='general',
            category='orientation',
            start_time=time(9, 0),
            end_time=time(10, 0),
        )
        ClassSession.objects.create(
            template=citybuild,
            session_date=timezone.localdate() + timedelta(days=4),
            start_time=time(10, 0),
            end_time=time(11, 0),
            location='3120 Mission St',
            capacity=20,
        )
        ClassSession.objects.create(
            template=general,
            session_date=timezone.localdate() + timedelta(days=4),
            start_time=time(9, 0),
            end_time=time(10, 0),
            capacity=20,
        )

        missing = self.api.get('/api/classes/upcoming/')
        self.assertEqual(missing.status_code, 400)

        response = self.api.get('/api/classes/upcoming/?program=citybuild')
        self.assertEqual(response.status_code, 200)
        results = response.json()['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['template_name'], 'City Build Orientation')
        self.assertEqual(results[0]['program'], 'citybuild')
        self.assertGreater(results[0]['spots_remaining'], 0)

    def test_citybuild_signup_enrolls_in_chosen_info_session(self):
        template = ClassTemplate.objects.create(
            name='City Build Info Session',
            program='citybuild',
            category='orientation',
            start_time=time(10, 0),
            end_time=time(11, 0),
        )
        session = ClassSession.objects.create(
            template=template,
            session_date=timezone.localdate() + timedelta(days=6),
            start_time=time(10, 0),
            end_time=time(11, 0),
            capacity=20,
        )
        payload = {
            **self._registration_payload(),
            'training_interest': 'citybuild',
            'class_session_id': session.pk,
        }
        response = self.api.post('/api/clients/', payload, format='json')
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.training_interest, 'citybuild')
        self.assertEqual(client.citybuild_stage, Client.CITYBUILD_STAGE_GENERAL_INTEREST)
        self.assertTrue(
            ClassEnrollment.objects.filter(
                client=client, session=session, status='registered'
            ).exists()
        )

    def test_guard_card_signup_enrolls_orientation_and_required_training(self):
        orientation = ClassTemplate.objects.create(
            name='Guard Card Orientation',
            program='guard_card',
            category='orientation',
            start_time=time(9, 0),
            end_time=time(12, 0),
        )
        required = ClassTemplate.objects.create(
            name='Guard Card Required Training',
            program='guard_card',
            category='training',
            start_time=time(9, 0),
            end_time=time(17, 0),
        )
        orientation_session = ClassSession.objects.create(
            template=orientation,
            session_date=timezone.localdate() + timedelta(days=3),
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=20,
        )
        training_session = ClassSession.objects.create(
            template=required,
            session_date=timezone.localdate() + timedelta(days=10),
            start_time=time(9, 0),
            end_time=time(17, 0),
            capacity=20,
        )
        listed = self.api.get('/api/classes/upcoming/?program=guard_card')
        self.assertEqual(listed.status_code, 200)
        groups = {row['template_name']: row['signup_group'] for row in listed.json()['results']}
        self.assertEqual(groups['Guard Card Orientation'], 'orientation')
        self.assertEqual(groups['Guard Card Required Training'], 'required_training')

        payload = {
            **self._registration_payload(),
            'training_interest': 'guard_card',
            'class_session_ids': [orientation_session.pk, training_session.pk],
        }
        response = self.api.post('/api/clients/', payload, format='json')
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        enrolled = set(
            ClassEnrollment.objects.filter(client=client, status='registered').values_list(
                'session_id', flat=True
            )
        )
        self.assertEqual(enrolled, {orientation_session.pk, training_session.pk})

    def test_citybuild_signup_still_saves_if_class_session_is_invalid(self):
        payload = {
            **self._registration_payload(),
            'training_interest': 'citybuild',
            'class_session_id': 999999,
        }
        response = self.api.post('/api/clients/', payload, format='json')
        self.assertEqual(response.status_code, 201)
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.training_interest, 'citybuild')
        self.assertFalse(ClassEnrollment.objects.filter(client=client).exists())

    @override_settings(
        SSN_ACTIVE_KEY_ID='v1',
        SSN_ENCRYPTION_KEYS={'v1': TEST_SSN_KEY},
    )
    def test_public_registration_encrypts_and_does_not_return_ssn(self):
        payload = {**self._registration_payload(), 'ssn': '123-45-6789'}
        response = self.api.post('/api/clients/', payload, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertNotIn('ssn', response.json())
        self.assertNotIn('ssn_last4', response.json())
        self.assertNotIn('ssn_key_id', response.json())
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.ssn, '123-45-6789')
        self.assertEqual(client.ssn_last4, '6789')

        with connection.cursor() as cursor:
            cursor.execute('SELECT ssn FROM clients_client WHERE id = %s', [client.pk])
            stored_ssn = cursor.fetchone()[0]
        self.assertTrue(stored_ssn.startswith('enc:v1:'))
        self.assertNotIn('123-45-6789', stored_ssn)

    @override_settings(SSN_ACTIVE_KEY_ID='v1', SSN_ENCRYPTION_KEYS={})
    def test_public_registration_without_encryption_keys_still_saves(self):
        payload = {**self._registration_payload(), 'ssn': '123-45-6789'}
        response = self.api.post('/api/clients/', payload, format='json')

        self.assertEqual(response.status_code, 201)
        self.assertNotIn('Upload failed while saving files', response.json().get('detail', ''))
        client = Client.objects.get(pk=response.json()['id'])
        self.assertEqual(client.first_name, 'Public')
        self.assertEqual(client.ssn, '123-45-6789')

    def test_public_registration_rejects_invalid_ssn(self):
        payload = {**self._registration_payload(), 'ssn': '1234'}
        response = self.api.post('/api/clients/', payload, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertIn('ssn', response.json())


@override_settings(
    SSN_ACTIVE_KEY_ID='v1',
    SSN_ENCRYPTION_KEYS={'v1': TEST_SSN_KEY},
)
class SSNEncryptionBackfillTests(TestCase):
    def test_backfill_encrypts_legacy_rows_and_is_idempotent(self):
        client = Client.objects.create(
            first_name='Legacy',
            last_name='Client',
            phone='4155550101',
            gender='P',
        )
        with connection.cursor() as cursor:
            cursor.execute(
                'UPDATE clients_client SET ssn = %s, ssn_last4 = %s, ssn_key_id = %s WHERE id = %s',
                ['987-65-4321', '', '', client.pk],
            )

        call_command('backfill_ssn_encryption', stdout=StringIO())
        call_command('backfill_ssn_encryption', stdout=StringIO())

        client.refresh_from_db()
        self.assertEqual(client.ssn, '987-65-4321')
        self.assertEqual(client.ssn_last4, '4321')
        self.assertEqual(client.ssn_key_id, 'v1')
        with connection.cursor() as cursor:
            cursor.execute('SELECT ssn FROM clients_client WHERE id = %s', [client.pk])
            self.assertTrue(cursor.fetchone()[0].startswith('enc:v1:'))


class PitStopApplicationReviewTests(TestCase):
    """The review pipeline that replaced the paper application stack."""

    def setUp(self):
        self.api = APIClient()
        self.client_record = Client.objects.create(
            first_name='Dana',
            last_name='Ruiz',
            phone='(628) 555-0142',
            gender='F',
            dob=date(1994, 5, 20),
            training_interest='pit_stop',
        )
        self.application = PitStopApplication.objects.create(
            client=self.client_record,
            position_applied_for='Pit Stop Attendant',
        )

    def test_a_new_application_starts_in_needs_review(self):
        self.assertEqual(self.application.review_status, PitStopApplication.REVIEW_NEW)

    def test_age_and_area_code_come_from_the_client_record(self):
        self.assertEqual(self.application.area_code, '628')
        expected_age = self.client_record.age
        self.assertEqual(self.application.applicant_age, expected_age)

    def test_area_code_handles_a_leading_country_code(self):
        self.client_record.phone = '+1 415 555 0199'
        self.client_record.save(update_fields=['phone'])
        self.application.refresh_from_db()
        self.assertEqual(self.application.area_code, '415')

    def test_age_is_blank_rather_than_wrong_without_a_birth_date(self):
        self.client_record.dob = None
        self.client_record.save(update_fields=['dob'])
        self.application.refresh_from_db()
        self.assertIsNone(self.application.applicant_age)

    def test_resume_shows_as_on_file_when_uploaded_as_a_document(self):
        self.assertFalse(self.application.has_resume)
        Document.objects.create(
            client=self.client_record,
            title='Resume',
            doc_type='resume',
            file=SimpleUploadedFile('resume.pdf', b'%PDF-1.4', content_type='application/pdf'),
            uploaded_by='staff',
        )
        self.assertTrue(self.application.has_resume)

    def test_an_applicant_cannot_set_their_own_review_status(self):
        response = self.api.post(
            '/api/pitstop-applications/',
            {
                'client': self.client_record.pk,
                'position_applied_for': 'Pit Stop Attendant',
                'review_status': PitStopApplication.REVIEW_MOVING_FORWARD,
                'review_notes': 'Please hire me',
                'reviewed_by': 'Not A Real Reviewer',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        public_body = response.json()
        for private_field in [
            'review_status',
            'interviewed_on',
            'review_notes',
            'reviewed_by',
            'review_updated_at',
        ]:
            self.assertNotIn(private_field, public_body)
        created = PitStopApplication.objects.get(pk=public_body['id'])
        self.assertEqual(created.review_status, PitStopApplication.REVIEW_NEW)
        self.assertEqual(created.review_notes, '')
        self.assertEqual(created.reviewed_by, '')

    def test_authenticated_generic_api_still_does_not_expose_review_decisions(self):
        User = get_user_model()
        staff = User.objects.create_user(
            username='private_review_reader',
            password='staffpass123',
            role='case_manager',
        )
        self.application.review_status = PitStopApplication.REVIEW_NOT_MOVING_FORWARD
        self.application.review_notes = 'Internal decision only'
        self.application.reviewed_by = 'Rosa Lane'
        self.application.save()
        self.api.force_authenticate(staff)

        response = self.api.get(f'/api/pitstop-applications/{self.application.pk}/')

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertNotIn('review_status', body)
        self.assertNotIn('review_notes', body)
        self.assertNotIn('reviewed_by', body)

    def test_public_create_stores_paper_fields_and_program_answers(self):
        response = self.api.post(
            '/api/pitstop-applications/',
            {
                'client': self.client_record.pk,
                'position_applied_for': 'Pit Stop Attendant',
                'can_work_us': True,
                'employment_desired': ['full_time'],
                'weekly_schedule': {'Monday': ['7-4']},
                'employment_history': [
                    {
                        'company_name': 'Cafe Luna',
                        'dates_of_employment': '2023-2024',
                        'city': 'San Francisco',
                        'state': 'CA',
                        'manager_name': 'Lee',
                        'manager_phone': '4155550100',
                        'job_title': 'Barista',
                        'responsibilities': 'Opened the shop and trained new staff.',
                    }
                ],
                'high_school_name': 'Mission High',
                'high_school_city': 'San Francisco',
                'high_school_state': 'CA',
                'what_is_pit_stop': 'A workforce training program, not a job.',
                'why_participate': 'I want job experience.',
                'goals_after_program': 'Find lasting work in facilities.',
                'how_program_supports_goals': 'Practice showing up and working with the public.',
                'signature_name': 'Dana Ruiz',
                'signed_on': '2026-09-04',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        created = PitStopApplication.objects.get(pk=response.json()['id'])
        self.assertEqual(created.high_school_name, 'Mission High')
        self.assertEqual(created.what_is_pit_stop, 'A workforce training program, not a job.')
        self.assertEqual(created.signature_name, 'Dana Ruiz')
        self.assertEqual(created.employment_history[0]['company_name'], 'Cafe Luna')

    @override_settings(
        AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
        AZURE_COMMUNICATION_SMS_FROM='+15555550123',
        SMS_PITSTOP_APPLICATION_ENABLED=True,
        SMS_INTERNAL_ONLY=False,
        SMS_APPEND_COMPLIANCE_FOOTER=False,
        PITSTOP_APPLICATION_ALERT_EMAILS='',
    )
    @patch('clients.notifications._sms_client')
    def test_submitting_texts_a_thank_you_with_the_review_window(self, sms_client_mock):
        class SmsResult:
            successful = True
            message_id = 'msg-pitstop-1'
            http_status_code = 202
            error_message = None

        sms_client_mock.return_value.send.return_value = [SmsResult()]
        response = self.api.post(
            '/api/pitstop-applications/',
            {
                'client': self.client_record.pk,
                'position_applied_for': 'Pit Stop Attendant',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        sms_client_mock.return_value.send.assert_called_once()
        body = sms_client_mock.return_value.send.call_args.kwargs['message']
        self.assertIn('thank you for applying', body.lower())
        self.assertIn('2 to 3 weeks', body)
        self.assertIn('not a job offer', body.lower())
        log = ClientTextMessage.objects.get(purpose=ClientTextMessage.PURPOSE_PITSTOP_APPLICATION)
        self.assertEqual(log.status, ClientTextMessage.STATUS_SENT)
        self.assertEqual(log.client_id, self.client_record.pk)

    @override_settings(SMS_PITSTOP_APPLICATION_ENABLED=False)
    @patch('clients.notifications._sms_client')
    def test_thank_you_text_stays_off_when_the_switch_is_off(self, sms_client_mock):
        response = self.api.post(
            '/api/pitstop-applications/',
            {
                'client': self.client_record.pk,
                'position_applied_for': 'Pit Stop Attendant',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        sms_client_mock.assert_not_called()


class StaffPitStopApplicationReviewApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='ps_reviewer',
            password='staffpass123',
            email='ps@example.com',
            first_name='Rosa',
            last_name='Lane',
            role='case_manager',
        )
        self.client_record = Client.objects.create(
            first_name='Dana',
            last_name='Ruiz',
            phone='(628) 555-0142',
            gender='F',
            dob=date(1994, 5, 20),
            training_interest='pit_stop',
            address='123 Mission St',
            city='San Francisco',
            state='CA',
            zip_code='94110',
        )
        self.application = PitStopApplication.objects.create(
            client=self.client_record,
            position_applied_for='Pit Stop Attendant',
            what_is_pit_stop='A workforce program.',
            why_participate='I want experience.',
            goals_after_program='Find a job.',
            how_program_supports_goals='Practice work habits.',
            signature_name='Dana Ruiz',
        )
        self.http = DjangoTestClient()
        self.http.login(username='ps_reviewer', password='staffpass123')

    def test_list_shows_new_applications_for_staff(self):
        response = self.http.get('/api/staff/pitstop-applications/?status=new')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['total'], 1)
        self.assertEqual(body['results'][0]['full_name'], self.client_record.full_name)
        self.assertEqual(body['results'][0]['id'], self.application.pk)

    def test_detail_includes_program_answers_and_contact(self):
        response = self.http.get(f'/api/staff/pitstop-applications/{self.application.pk}/')
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['what_is_pit_stop'], 'A workforce program.')
        self.assertEqual(body['address'], '123 Mission St')
        self.assertEqual(body['signature_name'], 'Dana Ruiz')

    def test_staff_can_update_review_status_and_notes(self):
        response = self.http.patch(
            f'/api/staff/pitstop-applications/{self.application.pk}/',
            data=json.dumps({
                'review_status': PitStopApplication.REVIEW_INTERVIEWED,
                'review_notes': 'Strong answers. Check schedule.',
                'interviewed_on': '2026-09-10',
            }),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        self.application.refresh_from_db()
        self.assertEqual(self.application.review_status, PitStopApplication.REVIEW_INTERVIEWED)
        self.assertEqual(self.application.review_notes, 'Strong answers. Check schedule.')
        self.assertEqual(str(self.application.interviewed_on), '2026-09-10')
        self.assertIn('Rosa', self.application.reviewed_by)


class PitStopApplicationAdminTests(TestCase):
    def setUp(self):
        from .admin import PitStopApplicationAdmin

        self.site = AdminSite()
        self.admin = PitStopApplicationAdmin(PitStopApplication, self.site)
        User = get_user_model()
        self.reviewer = User.objects.create_user(
            username='pitstop_reviewer',
            password='staffpass123',
            email='reviewer@example.com',
            first_name='Rosa',
            last_name='Lane',
            role='case_manager',
        )
        self.applications = []
        for first_name, phone, dob in [
            ('Young', '4155550111', date(2004, 1, 10)),
            ('Middle', '6285550122', date(1985, 1, 10)),
            ('Older', '5105550133', date(1962, 1, 10)),
        ]:
            client_record = Client.objects.create(
                first_name=first_name,
                last_name='Applicant',
                phone=phone,
                gender='M',
                dob=dob,
                training_interest='pit_stop',
            )
            self.applications.append(
                PitStopApplication.objects.create(
                    client=client_record, position_applied_for='Pit Stop Attendant'
                )
            )

    def test_bulk_action_records_the_status_and_who_decided(self):
        request = type('Req', (), {'user': self.reviewer})()
        with patch.object(self.admin, 'message_user'):
            self.admin.mark_interviewed(request, PitStopApplication.objects.all())

        for app in PitStopApplication.objects.all():
            self.assertEqual(app.review_status, PitStopApplication.REVIEW_INTERVIEWED)
            self.assertIn('Rosa', app.reviewed_by)
            self.assertIsNotNone(app.review_updated_at)

    def test_age_filter_narrows_to_one_applicant(self):
        from .admin import ApplicantAgeFilter

        filt = ApplicantAgeFilter(
            None, {'age_band': ['35_44']}, PitStopApplication, self.admin
        )
        results = filt.queryset(None, PitStopApplication.objects.all())
        self.assertEqual([a.client.first_name for a in results], ['Middle'])

    def test_area_code_filter_narrows_to_one_applicant(self):
        from .admin import ApplicantAreaCodeFilter

        filt = ApplicantAreaCodeFilter(
            None, {'area_code': ['510']}, PitStopApplication, self.admin
        )
        results = filt.queryset(None, PitStopApplication.objects.all())
        self.assertEqual([a.client.first_name for a in results], ['Older'])

    def test_resume_filter_finds_applications_still_missing_one(self):
        from .admin import ApplicantResumeFilter

        filt = ApplicantResumeFilter(None, {'resume': ['no']}, PitStopApplication, self.admin)
        results = filt.queryset(None, PitStopApplication.objects.all())
        self.assertEqual(results.count(), 3)


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class SelfServeDocumentUploadTests(TestCase):
    """The signup form attaches files after the client record exists."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.api = APIClient()
        self.url = '/api/kiosk/check-in/upload-document/'
        self.client_record = Client.objects.create(
            first_name='Upload',
            last_name='Tester',
            phone='4155551234',
            gender='M',
        )

    def _post(self, **overrides):
        payload = {
            'client_id': self.client_record.pk,
            'phone': '4155551234',
            'doc_type': 'resume',
            'file': SimpleUploadedFile('resume.pdf', b'%PDF-1.4 fake', content_type='application/pdf'),
        }
        payload.update(overrides)
        return self.api.post(self.url, payload, format='multipart')

    def test_resume_upload_also_fills_the_client_resume_field(self):
        response = self._post()
        self.assertEqual(response.status_code, 201)
        self.client_record.refresh_from_db()
        self.assertTrue(self.client_record.documents.filter(doc_type='resume').exists())
        self.assertTrue(self.client_record.has_resume)

    def test_id_upload_still_works_without_a_doc_type(self):
        response = self._post(
            doc_type='',
            file=SimpleUploadedFile('license.jpg', b'fakejpeg', content_type='image/jpeg'),
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(self.client_record.documents.filter(doc_type='id').exists())

    def test_a_word_document_is_not_accepted_as_an_id(self):
        response = self._post(
            doc_type='id',
            file=SimpleUploadedFile('resume.docx', b'fake', content_type='application/msword'),
        )
        self.assertEqual(response.status_code, 400)

    def test_other_document_types_are_refused(self):
        response = self._post(doc_type='ssn_card')
        self.assertEqual(response.status_code, 400)

    def test_a_mismatched_phone_cannot_attach_files_to_someone_else(self):
        response = self._post(phone='4155559999')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self.client_record.documents.exists())


@override_settings(
    MEDIA_ROOT=TEST_MEDIA_ROOT,
    SSN_ACTIVE_KEY_ID='v1',
    SSN_ENCRYPTION_KEYS={},
)
class ProductionSaveAndUploadWithoutSsnKeysTests(TestCase):
    """
    Production Azure has no SSN_ENCRYPTION_KEYS and no staging slot.
    Signup, file attach after create, and staff save must keep working.
    """

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.api = APIClient()
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='prod_staff',
            password='staffpass123',
            email='prod@example.com',
            role='case_manager',
        )

    def _registration_payload(self):
        return {
            'first_name': 'Prod',
            'last_name': 'Signup',
            'phone': '4155554242',
            'gender': 'M',
            'ssn': '123-45-6789',
            'training_interest': 'capsa',
            'sf_resident': 'yes',
            'neighborhood': 'mission',
            'demographic_info': 'other',
            'language': 'en',
            'highest_degree': 'hs',
            'employment_status': 'unemployed',
            'referral_source': 'walk_in',
        }

    def test_signup_then_resume_and_id_upload_then_staff_save(self):
        create = self.api.post('/api/clients/', self._registration_payload(), format='json')
        self.assertEqual(create.status_code, 201, create.content)
        client_id = create.json()['id']
        client = Client.objects.get(pk=client_id)
        self.assertEqual(client.ssn, '123-45-6789')

        resume = self.api.post(
            '/api/kiosk/check-in/upload-document/',
            {
                'client_id': client_id,
                'phone': '4155554242',
                'doc_type': 'resume',
                'file': SimpleUploadedFile(
                    'resume.pdf', b'%PDF-1.4 fake resume', content_type='application/pdf'
                ),
            },
            format='multipart',
        )
        self.assertEqual(resume.status_code, 201, resume.content)

        photo_id = self.api.post(
            '/api/kiosk/check-in/upload-document/',
            {
                'client_id': client_id,
                'phone': '4155554242',
                'doc_type': 'id',
                'file': SimpleUploadedFile(
                    'license.jpg', b'fakejpeg', content_type='image/jpeg'
                ),
            },
            format='multipart',
        )
        self.assertEqual(photo_id.status_code, 201, photo_id.content)

        client.refresh_from_db()
        self.assertTrue(client.documents.filter(doc_type='resume').exists())
        self.assertTrue(client.documents.filter(doc_type='id').exists())
        self.assertTrue(client.has_resume)
        self.assertEqual(client.ssn, '123-45-6789')

        staff_http = DjangoTestClient()
        staff_http.login(username='prod_staff', password='staffpass123')
        patch = staff_http.patch(
            f'/api/staff/clients/{client_id}/',
            data={
                'first_name': 'Prod',
                'last_name': 'Signup',
                'phone': '4155554242',
                'status': 'active',
                'training_interest': 'citybuild',
            },
            content_type='application/json',
        )
        self.assertEqual(patch.status_code, 200, patch.content)
        client.refresh_from_db()
        self.assertEqual(client.training_interest, 'citybuild')
        self.assertEqual(client.ssn, '123-45-6789')

    def test_full_model_save_with_ssn_does_not_error(self):
        client = Client.objects.create(
            first_name='Admin',
            last_name='Path',
            phone='4155554343',
            gender='F',
            ssn='987-65-4321',
        )
        client.address = '123 Mission St'
        client.save()
        client.refresh_from_db()
        self.assertEqual(client.ssn, '987-65-4321')
        self.assertEqual(client.address, '123 Mission St')

    @override_settings(SSN_ENCRYPTION_KEYS={'v1': 'not-a-valid-fernet-key'})
    def test_malformed_encryption_keys_do_not_block_signup_or_upload(self):
        create = self.api.post('/api/clients/', self._registration_payload(), format='json')
        self.assertEqual(create.status_code, 201, create.content)
        client_id = create.json()['id']

        upload = self.api.post(
            '/api/kiosk/check-in/upload-document/',
            {
                'client_id': client_id,
                'phone': '4155554242',
                'doc_type': 'resume',
                'file': SimpleUploadedFile(
                    'resume.pdf', b'%PDF-1.4 fake resume', content_type='application/pdf'
                ),
            },
            format='multipart',
        )
        self.assertEqual(upload.status_code, 201, upload.content)
        client = Client.objects.get(pk=client_id)
        self.assertEqual(client.ssn, '123-45-6789')
        self.assertTrue(client.documents.filter(doc_type='resume').exists())


@override_settings(
    TEAMS_STALE_ALERTS_ENABLED=True,
    TEAMS_STALE_APPLICANT_DAYS=21,
    TEAMS_ALERT_EMAIL='MHHALLSTAFF@missionhiringhall.org',
    TEAMS_WEBHOOK_URL='',
    TEAMS_GRAPH_CLIENT_ID='',
    TEAMS_ALERT_JOB_SECRET='job-secret-test',
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    STAFF_APP_BASE_URL='https://example.test/staff',
)
class StaleApplicantTeamsAlertTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()

    def _applicant(self, **kwargs):
        days = kwargs.pop('days_ago', 22)
        client = Client.objects.create(
            first_name=kwargs.pop('first_name', 'Ana'),
            last_name=kwargs.pop('last_name', 'Lopez'),
            phone=kwargs.pop('phone', '4155550100'),
            gender=kwargs.pop('gender', 'F'),
            training_interest=kwargs.pop('training_interest', 'citybuild'),
            status=kwargs.pop('status', 'active'),
            **kwargs,
        )
        Client.objects.filter(pk=client.pk).update(
            created_at=timezone.now() - timedelta(days=days)
        )
        client.refresh_from_db()
        return client

    def test_stale_citybuild_applicant_is_emailed_to_the_teams_channel(self):
        from django.core import mail

        stale = self._applicant(training_interest='citybuild', first_name='Ana')
        self._applicant(days_ago=5, first_name='New', phone='4155550101')

        result = send_stale_applicant_alerts(today=self.today)
        self.assertEqual(result['due'], 1)
        self.assertEqual(result['sent'], 1)
        self.assertEqual(result['channel'], 'email')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Ana Lopez', mail.outbox[0].body)
        self.assertIn('City Build', mail.outbox[0].body)
        self.assertIn(f'/#/clients/{stale.pk}', mail.outbox[0].body)
        self.assertTrue(ApplicantStaleAlert.objects.filter(client=stale).exists())

    def test_a_case_note_counts_as_outreach_and_skips_the_alert(self):
        from django.core import mail

        client = self._applicant(first_name='Noted')
        CaseNote.objects.create(
            client=client,
            staff_member='Staff',
            note_type='follow_up',
            content='Called, left a voicemail.',
        )
        result = send_stale_applicant_alerts(today=self.today)
        self.assertEqual(result['due'], 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_pit_stop_position_is_included_in_applied_for(self):
        from django.core import mail

        client = self._applicant(
            training_interest='pit_stop',
            first_name='Diego',
            last_name='Cruz',
            phone='4155550102',
        )
        PitStopApplication.objects.create(
            client=client,
            position_applied_for='Site supervisor',
            can_work_us=True,
        )
        result = send_stale_applicant_alerts(today=self.today)
        self.assertEqual(result['sent'], 1)
        self.assertIn('Pit Stop — Site supervisor', mail.outbox[0].body)

    def test_already_alerted_applicants_are_not_posted_again(self):
        from django.core import mail

        self._applicant(first_name='Once')
        first = send_stale_applicant_alerts(today=self.today)
        self.assertEqual(first['sent'], 1)
        second = send_stale_applicant_alerts(today=self.today)
        self.assertEqual(second['due'], 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_job_endpoint_requires_the_secret_and_posts(self):
        from django.core import mail

        self._applicant(first_name='Job')
        http = DjangoTestClient()
        denied = http.post('/api/jobs/stale-applicant-alerts/')
        self.assertEqual(denied.status_code, 403)
        ok = http.post('/api/jobs/stale-applicant-alerts/?token=job-secret-test')
        self.assertEqual(ok.status_code, 200, ok.content)
        body = ok.json()
        self.assertEqual(body['sent'], 1)
        self.assertEqual(len(mail.outbox), 1)


class SignupListAdminTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.admin = ClientAdmin(Client, self.site)
        self.amina = Client.objects.create(
            first_name='Amina',
            last_name='Diallo',
            phone='+1 (628) 555-0101',
            email='amina@example.com',
            gender='F',
            dob=date(1996, 4, 2),
            training_interest='guard_card',
            neighborhood='mission',
            employment_status='unemployed',
            demographic_info='hispanic_latinx',
            highest_degree='phd',
            additional_notes='private case detail should stay off the list',
        )
        self.luis = Client.objects.create(
            first_name='Luis',
            last_name='Chen',
            phone='4155550199',
            email='luis@example.com',
            gender='M',
            training_interest='general',
        )
        self.rosa = Client.objects.create(
            first_name='Rosa',
            last_name='Núñez',
            phone='5105550144',
            email='rosa@example.com',
            gender='F',
            training_interest='citybuild',
            citybuild_stage=Client.CITYBUILD_STAGE_ENROLLED,
        )
        self.sam = Client.objects.create(
            first_name='Sam',
            last_name='Park',
            phone='4155550177',
            email='sam@example.com',
            gender='M',
            training_interest='pit_stop',
            pit_stop_stage=Client.PIT_STOP_STAGE_WORKER,
        )
        Document.objects.create(
            client=self.amina,
            title='Resume',
            doc_type='resume',
            file=SimpleUploadedFile('amina.pdf', b'%PDF-1.4 resume', content_type='application/pdf'),
            uploaded_by='staff',
        )
        orientation = ClassTemplate.objects.create(
            name='Guard Card Orientation',
            category='guard_orientation',
            program='guard_card',
            location='3120 Mission St',
            start_time=time(9, 0),
            end_time=time(12, 0),
        )
        orientation_date = ClassSession.objects.create(
            template=orientation,
            session_date=timezone.localdate() + timedelta(days=3),
            start_time=time(9, 0),
            end_time=time(12, 0),
            location='3120 Mission St',
        )
        ignored = ClassTemplate.objects.create(
            name='Should Not Count',
            category='training',
            program='general',
            start_time=time(13, 0),
            end_time=time(15, 0),
        )
        ignored_date = ClassSession.objects.create(
            template=ignored,
            session_date=timezone.localdate() + timedelta(days=4),
            start_time=time(13, 0),
            end_time=time(15, 0),
        )
        ClassEnrollment.objects.create(session=orientation_date, client=self.amina, status='registered')
        ClassEnrollment.objects.create(session=ignored_date, client=self.luis, status='no_show')

    def _rows(self):
        from clients.signup_list import signup_rows

        return {
            row['name']: row
            for row in signup_rows(Client.objects.filter(
                pk__in=[self.amina.pk, self.luis.pk, self.rosa.pk, self.sam.pk],
            ))
        }

    def test_rows_are_contact_facts_without_evaluations(self):
        rows = self._rows()
        amina = rows['Amina Diallo']
        self.assertEqual(amina['phone'], '+1 (628) 555-0101')
        self.assertEqual(amina['area_code'], '628')
        self.assertEqual(amina['age'], str(self.amina.age))
        self.assertEqual(amina['email'], 'amina@example.com')
        self.assertEqual(amina['program'], 'Security Guard Card Training')
        self.assertEqual(amina['enrolled'], 'Yes - Guard Card Orientation')
        self.assertEqual(amina['resume'], 'Yes')
        self.assertEqual(amina['signed_up'], timezone.localtime(self.amina.created_at).strftime('%Y-%m-%d'))
        self.assertEqual(rows['Luis Chen']['enrolled'], 'No')
        self.assertEqual(rows['Luis Chen']['resume'], 'No')
        self.assertEqual(rows['Luis Chen']['area_code'], '415')
        self.assertEqual(rows['Rosa Núñez']['enrolled'], 'Yes')
        self.assertEqual(rows['Rosa Núñez']['program'], 'City Build')
        self.assertEqual(rows['Sam Park']['enrolled'], 'Yes')
        self.assertEqual(rows['Sam Park']['program'], 'Pit Stop')
        from clients.signup_list import signup_rows

        ordered = signup_rows(Client.objects.filter(
            pk__in=[self.amina.pk, self.luis.pk, self.rosa.pk, self.sam.pk],
        ))
        self.assertEqual(
            [row['name'] for row in ordered],
            ['Luis Chen', 'Amina Diallo', 'Rosa Núñez', 'Sam Park'],
        )

    def test_csv_and_pdf_downloads_skip_private_fields(self):
        import csv
        from io import StringIO

        from clients.signup_list import signup_list_csv, signup_list_pdf, signup_rows

        selected = Client.objects.filter(pk__in=[self.amina.pk, self.luis.pk, self.rosa.pk, self.sam.pk])
        rows = signup_rows(selected)
        body = signup_list_csv(rows)
        parsed = list(csv.reader(StringIO(body)))
        self.assertEqual(
            parsed[0],
            ['Name', 'Phone', 'Area code', 'Age', 'Email', 'Program', 'Enrolled', 'Resume on file', 'Signed up'],
        )
        flat = body
        self.assertIn('Amina Diallo', flat)
        self.assertIn('628', flat)
        self.assertIn('Yes - Guard Card Orientation', flat)
        self.assertNotIn('private case detail', flat)
        self.assertNotIn('Unemployed', flat)
        self.assertNotIn('Mission District', flat)
        self.assertNotIn('Hispanic or Latinx', flat)
        self.assertNotIn('Doctorate', flat)
        self.assertNotIn('Should Not Count', flat)
        self.assertNotIn('No Show', flat)

        pdf = self.admin.download_signup_list_pdf(None, selected)
        self.assertEqual(pdf['Content-Type'], 'application/pdf')
        self.assertIn('attachment;', pdf['Content-Disposition'])
        self.assertIn('signup_list_', pdf['Content-Disposition'])
        self.assertTrue(pdf.content.startswith(b'%PDF'))
        self.assertGreater(len(pdf.content), 1000)
        signup_list_pdf(rows)

        csv_response = self.admin.download_signup_list_csv(None, selected)
        self.assertIn('text/csv', csv_response['Content-Type'])
        downloaded = csv_response.content.decode('utf-8-sig')
        self.assertIn('Rosa Núñez', downloaded)
        self.assertNotIn('private case detail', downloaded)

    def test_program_filter_keeps_one_programs_signups(self):
        from django.test import RequestFactory

        from clients.admin import ProgramListFilter

        request = RequestFactory().get('/admin/clients/client/', {'training_interest': 'guard_card'})
        program_filter = ProgramListFilter(
            request,
            {'training_interest': ['guard_card']},
            Client,
            self.admin,
        )
        matched = program_filter.queryset(request, Client.objects.all())
        self.assertEqual(list(matched), [self.amina])

    def test_clients_changelist_offers_pdf_and_csv_actions(self):
        User = get_user_model()
        staff = User.objects.create_superuser(
            username='signup_list_admin',
            password='testpass123',
            email='signup-list@example.com',
        )
        http = DjangoTestClient()
        http.force_login(staff)
        response = http.get('/admin/clients/client/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Download signup list (PDF)')
        self.assertContains(response, 'Download signup list (CSV)')
        self.assertContains(response, 'By program')

