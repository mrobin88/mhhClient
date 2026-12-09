import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client as DjangoTestClient
from django.test import TestCase, override_settings

from clients.admin import ClientAdmin
from clients.models import Client
from clients.models_extensions import ClientTextMessage, TextCampaignRecipient
from clients.notifications import process_inbound_sms


def _sent_result():
    class SmsResult:
        successful = True
        message_id = 'msg-campaign-1'
        http_status_code = 202
        error_message = None

    return [SmsResult()]


@override_settings(
    AZURE_COMMUNICATION_CONNECTION_STRING='endpoint=https://example.test/;accesskey=fake',
    AZURE_COMMUNICATION_SMS_FROM='+15555550123',
    SMS_APPEND_COMPLIANCE_FOOTER=True,
)
class TextCampaignTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.staff = User.objects.create_user(
            username='text_mgr',
            password='staffpass123',
            email='texts@example.com',
            role='case_manager',
            first_name='Ada',
            last_name='Staff',
        )
        self.ana = Client.objects.create(
            first_name='Ana',
            last_name='Alvarez',
            phone='4155550101',
            gender='F',
            training_interest='pit_stop',
            staff_name='Ada Staff',
        )
        self.zoe = Client.objects.create(
            first_name='Zoe',
            last_name='Alvarez',
            phone='(415) 555-0101',
            gender='F',
            training_interest='citybuild',
        )
        self.ben = Client.objects.create(
            first_name='Ben',
            last_name='Cho',
            phone='6285550199',
            gender='M',
            training_interest='general',
        )
        self.off = Client.objects.create(
            first_name='Off',
            last_name='List',
            phone='4155550177',
            gender='M',
            sms=False,
        )
        self.bad = Client.objects.create(
            first_name='No',
            last_name='Phone',
            phone='555',
            gender='P',
        )
        self.admin = User.objects.create_user(
            username='text_admin',
            password='staffpass123',
            email='textadmin@example.com',
            role='admin',
            first_name='Ava',
            last_name='Admin',
        )
        self.http = DjangoTestClient()
        self.http.login(username='text_mgr', password='staffpass123')

    def _approve(self, campaign_id):
        admin = DjangoTestClient()
        admin.login(username='text_admin', password='staffpass123')
        return admin.post(
            f'/api/staff/text-campaigns/{campaign_id}/send/',
            data='{}',
            content_type='application/json',
        )

    def test_new_clients_start_with_sms_checked(self):
        self.assertTrue(self.ana.sms)
        self.assertTrue(self.bad.sms)
        self.assertFalse(self.off.sms)
        self.assertIn('sms', ClientAdmin.list_editable)
        self.assertTrue(Client._meta.get_field('sms').default)

    def test_django_client_list_can_uncheck_sms(self):
        User = get_user_model()
        User.objects.create_superuser(
            username='sms_admin',
            email='sms-admin@example.com',
            password='supersecure123!',
        )
        admin = DjangoTestClient()
        admin.login(username='sms_admin', password='supersecure123!')
        response = admin.get('/admin/clients/client/')
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn('Ana Alvarez', body)
        self.assertIn('-sms', body)

    def test_preview_counts_phones_once_and_skips_unchecked(self):
        response = self.http.get('/api/staff/text-campaigns/')
        self.assertEqual(response.status_code, 200)
        audience = response.json()['audience']
        self.assertEqual(audience['will_text'], 2)
        self.assertEqual(audience['same_phone'], 1)
        self.assertEqual(audience['roster'], 3)
        self.assertEqual(audience['sms_off'], 1)
        self.assertEqual(audience['no_usable_phone'], 1)
        self.assertEqual(response.json()['campaigns'], [])

    @patch('clients.notifications._sms_client')
    def test_send_texts_each_number_once_and_opens_a_roster(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = _sent_result()

        response = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'June reminder', 'body': 'Come by the hall this week.'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 201, response.content)
        payload = response.json()
        self.assertEqual(payload['status'], 'needs_approval')
        self.assertEqual(payload['sent_count'], 0)
        self.assertEqual(payload['recipient_count'], 3)
        sms_client_mock.return_value.send.assert_not_called()

        blocked = self.http.post(
            f"/api/staff/text-campaigns/{payload['id']}/send/",
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(blocked.status_code, 403)
        sms_client_mock.return_value.send.assert_not_called()

        approved = self._approve(payload['id'])
        self.assertEqual(approved.status_code, 200, approved.content)
        payload = approved.json()
        self.assertEqual(payload['status'], 'sent')
        self.assertEqual(payload['approved_by_name'], 'Ava Admin')
        self.assertEqual(payload['sent_count'], 2)
        self.assertEqual(payload['skipped_count'], 1)
        self.assertEqual(payload['failed_count'], 0)
        self.assertEqual(len(payload['recipients']), 3)
        self.assertEqual(sms_client_mock.return_value.send.call_count, 2)

        names = {row['client_name']: row for row in payload['recipients']}
        self.assertEqual(names['Ana Alvarez']['status'], 'sent')
        self.assertEqual(names['Zoe Alvarez']['status'], 'skipped')
        self.assertEqual(names['Ben Cho']['status'], 'sent')
        self.assertNotIn('Off List', names)
        self.assertEqual(
            ClientTextMessage.objects.filter(purpose=ClientTextMessage.PURPOSE_CAMPAIGN).count(),
            2,
        )

        detail = self.http.get(f"/api/staff/text-campaigns/{payload['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()['title'], 'June reminder')

    @patch('clients.notifications._sms_client')
    def test_inbound_reply_lands_on_everyone_with_that_phone(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = _sent_result()
        created = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'Open house', 'body': 'Saturday at 10.'}),
            content_type='application/json',
        )
        self.assertEqual(created.status_code, 201)
        approved = self._approve(created.json()['id'])
        self.assertEqual(approved.status_code, 200, approved.content)

        process_inbound_sms(from_phone='4155550101', body='Yes I can come')

        rows = {
            row.client_id: row
            for row in TextCampaignRecipient.objects.filter(campaign_id=created.json()['id'])
        }
        self.assertEqual(rows[self.ana.pk].reply_body, 'Yes I can come')
        self.assertEqual(rows[self.zoe.pk].reply_body, 'Yes I can come')
        self.assertEqual(rows[self.ben.pk].reply_body, '')

        detail = self.http.get(f"/api/staff/text-campaigns/{created.json()['id']}/")
        self.assertEqual(detail.json()['reply_count'], 1)
        self.assertEqual(detail.json()['reply_rate'], 50)

    @patch('clients.notifications._sms_client')
    def test_note_and_uncheck_remove_someone_from_the_next_text(self, sms_client_mock):
        sms_client_mock.return_value.send.return_value = _sent_result()
        created = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'First', 'body': 'Hello from the hall.'}),
            content_type='application/json',
        )
        self.assertEqual(created.status_code, 201)
        ben = next(row for row in created.json()['recipients'] if row['client_id'] == self.ben.pk)

        noted = self.http.patch(
            f"/api/staff/text-campaigns/{created.json()['id']}/recipients/{ben['id']}/",
            data=json.dumps({'note': 'Called back, interested', 'sms': False}),
            content_type='application/json',
        )
        self.assertEqual(noted.status_code, 200, noted.content)
        self.assertEqual(noted.json()['note'], 'Called back, interested')
        self.assertFalse(noted.json()['sms'])
        self.ben.refresh_from_db()
        self.assertFalse(self.ben.sms)

        again = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'Second', 'body': 'One more note.'}),
            content_type='application/json',
        )
        self.assertEqual(again.status_code, 201)
        ids = {row['client_id'] for row in again.json()['recipients']}
        self.assertNotIn(self.ben.pk, ids)
        self.assertIn(self.ana.pk, ids)

    def test_client_page_can_uncheck_sms(self):
        response = self.http.patch(
            f'/api/staff/clients/{self.ana.pk}/',
            data=json.dumps({'sms': False}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.json()['sms'])
        self.ana.refresh_from_db()
        self.assertFalse(self.ana.sms)

    def test_empty_text_is_rejected(self):
        response = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'Nope', 'body': '   '}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(TextCampaignRecipient.objects.exists())

    @patch('clients.notifications._sms_client')
    def test_an_admin_can_decide_not_to_send(self, sms_client_mock):
        created = self.http.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'Hold', 'body': 'Not yet.'}),
            content_type='application/json',
        )
        self.assertEqual(created.status_code, 201)
        blocked = self.http.post(
            f"/api/staff/text-campaigns/{created.json()['id']}/decline/",
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(blocked.status_code, 403)

        admin = DjangoTestClient()
        admin.login(username='text_admin', password='staffpass123')
        declined = admin.post(
            f"/api/staff/text-campaigns/{created.json()['id']}/decline/",
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(declined.status_code, 200, declined.content)
        self.assertEqual(declined.json()['status'], 'declined')
        self.assertEqual(declined.json()['declined_by_name'], 'Ava Admin')

        approved = self._approve(created.json()['id'])
        self.assertEqual(approved.status_code, 400)
        sms_client_mock.return_value.send.assert_not_called()

    def test_non_staff_cannot_send(self):
        User = get_user_model()
        User.objects.create_user(
            username='volunteer_texter',
            password='staffpass123',
            role='volunteer',
        )
        guest = DjangoTestClient()
        guest.login(username='volunteer_texter', password='staffpass123')
        response = guest.post(
            '/api/staff/text-campaigns/',
            data=json.dumps({'title': 'Nope', 'body': 'Hello'}),
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 403)
