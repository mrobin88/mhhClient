from datetime import date, timedelta
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from clients.models import CaseNote, Client

from .codes import CODE_PATTERN
from .models import ClientBarcode, ClientVisit
from .visits import visit_summary

SCAN_URL = '/api/kiosk/check-in/scan/'


def make_client(first='Test'):
    return Client.objects.create(first_name=first, last_name='Visitor', phone='4155550101', gender='M')


class BarcodeTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = make_client()
        self.kiosk = APIClient()

    def scan(self, code):
        return self.kiosk.post(SCAN_URL, {'code': code}, format='json')

    def test_every_new_client_gets_their_own_code(self):
        other = make_client('Other')
        self.assertRegex(self.person.barcode.code, CODE_PATTERN)
        self.assertNotEqual(self.person.barcode.code, other.barcode.code)

    def test_editing_a_client_keeps_the_code(self):
        code = self.person.barcode.code
        self.person.first_name = 'Renamed'
        self.person.save()
        self.assertEqual(ClientBarcode.objects.get(client=self.person).code, code)

    def test_migration_gives_existing_clients_a_code(self):
        kept = self.person.barcode.code
        other = make_client('Other')
        ClientBarcode.objects.filter(client=other).delete()
        import_module('barcodes.migrations.0002_existing_clients').add_barcodes(apps, None)
        self.assertRegex(ClientBarcode.objects.get(client=other).code, CODE_PATTERN)
        self.assertEqual(ClientBarcode.objects.get(client=self.person).code, kept)

    def test_scan_checks_in_and_shares_only_a_first_name(self):
        response = self.scan(self.person.barcode.code)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data, {'first_name': 'Test', 'already_checked_in': False, 'texted': False})
        note = CaseNote.objects.get(client=self.person)
        self.assertEqual(note.staff_member, 'Self check-in (kiosk)')
        self.assertEqual(note.note_date, timezone.localdate())

    def test_double_scan_is_one_visit_but_coming_back_later_is_two(self):
        self.scan(self.person.barcode.code)
        self.assertTrue(self.scan(self.person.barcode.code).data['already_checked_in'])
        self.assertEqual(CaseNote.objects.count(), 1)
        CaseNote.objects.update(created_at=timezone.now() - timedelta(hours=2))
        self.assertFalse(self.scan(self.person.barcode.code).data['already_checked_in'])
        self.assertEqual(CaseNote.objects.count(), 2)

    def test_lower_case_and_spaces_still_scan(self):
        self.assertEqual(self.scan(f' {self.person.barcode.code.lower()} ').status_code, 201)

    def test_unknown_codes_save_nothing(self):
        for code in ('MHH1', 'MHH' + '0' * 13, str(self.person.pk), '', None, ['x'], '4155550101'):
            self.assertEqual(self.scan(code).status_code, 404, code)
        self.assertEqual(self.kiosk.post(SCAN_URL, ['x'], format='json').status_code, 404)
        self.assertFalse(CaseNote.objects.exists())

    def test_only_staff_can_see_a_barcode(self):
        url = f'/api/staff/clients/{self.person.pk}/barcode/'
        self.assertIn(self.kiosk.get(url).status_code, (401, 403))
        users = get_user_model().objects
        browser = APIClient()
        browser.force_login(users.create_user('visitor', password='x', role='volunteer'))
        self.assertEqual(browser.get(url).status_code, 403)
        browser.force_login(users.create_user('staff1', password='x', role='counselor'))
        self.assertEqual(browser.get(url).data, {'code': self.person.barcode.code, 'name': 'Test Visitor', 'profile': ''})
        self.assertEqual(browser.get('/api/staff/clients/999999/barcode/').status_code, 404)


class VisitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = make_client()
        self.kiosk = APIClient()

    def scan(self):
        return self.kiosk.post(SCAN_URL, {'code': self.person.barcode.code}, format='json')

    def phone_check_in(self):
        return self.kiosk.post('/api/kiosk/check-in/submit/', {
            'client_id': self.person.pk, 'phone': self.person.phone, 'visit_reason': 'Private reason',
        }, format='json')

    def test_scan_and_phone_check_in_on_one_day_are_one_visit(self):
        self.assertEqual(self.phone_check_in().status_code, 201)
        self.assertEqual(ClientVisit.objects.get().visit_date, timezone.localdate())
        CaseNote.objects.update(created_at=timezone.now() - timedelta(hours=2))
        self.assertEqual(self.scan().status_code, 201)
        self.assertEqual(ClientVisit.objects.count(), 1)

    def test_a_scan_alone_records_a_visit(self):
        self.scan()
        self.assertEqual(ClientVisit.objects.get().client, self.person)

    def test_staff_notes_are_not_visits(self):
        CaseNote.objects.create(client=self.person, staff_member='Staff', content='Called them')
        self.assertFalse(ClientVisit.objects.exists())

    @patch('barcodes.visits.timezone.localdate', return_value=date(2026, 2, 10))
    def test_summary_counts_by_month_across_new_year(self, _today):
        for day in (date(2026, 2, 1), date(2026, 2, 9), date(2025, 12, 31), date(2024, 2, 5)):
            ClientVisit.objects.create(client=self.person, visit_date=day)
        ClientVisit.objects.create(client=make_client('Other'), visit_date=date(2026, 2, 1))
        summary = visit_summary(self.person.pk)
        self.assertEqual(summary['total'], 4)
        self.assertEqual(
            [(row['month'], row['count']) for row in summary['months']],
            [('2026-02', 2), ('2026-01', 0), ('2025-12', 1), ('2025-11', 0), ('2025-10', 0), ('2025-09', 0)],
        )

    def test_card_shows_counts_but_not_dates_or_reasons(self):
        self.phone_check_in()
        response = self.kiosk.post('/api/card/', {'code': self.person.barcode.code}, format='json')
        self.assertEqual(response.data['visits']['total'], 1)
        self.assertNotIn(b'Private reason', response.content)
        self.assertNotIn(timezone.localdate().isoformat().encode(), response.content)
        self.assertNotIn('client_id', response.data)

    def test_only_staff_can_open_the_staff_visit_counts(self):
        url = f'/api/staff/clients/{self.person.pk}/visits/'
        self.assertIn(self.kiosk.get(url).status_code, (401, 403))
        users = get_user_model().objects
        browser = APIClient()
        browser.force_login(users.create_user('visitor', password='x', role='volunteer'))
        self.assertEqual(browser.get(url).status_code, 403)
        browser.force_login(users.create_user('staff1', password='x', role='counselor'))
        self.assertEqual(browser.get(url).data['total'], 0)
        self.assertEqual(browser.get('/api/staff/clients/999999/visits/').status_code, 404)

    def test_migration_counts_past_check_ins_once_per_day(self):
        for author, day in (
            ('Self check-in (kiosk)', date(2026, 1, 5)),
            ('Self check-in (kiosk)', date(2026, 1, 5)),
            ('Self check-in (kiosk)', date(2026, 1, 6)),
            ('Staff', date(2026, 1, 7)),
        ):
            CaseNote.objects.create(client=self.person, staff_member=author, content='x', note_date=day)
        import_module('barcodes.migrations.0004_past_visits').add_past_visits(apps, None)
        self.assertEqual(
            list(ClientVisit.objects.order_by('visit_date').values_list('visit_date', flat=True)),
            [date(2026, 1, 5), date(2026, 1, 6)],
        )


@override_settings(
    SMS_CHECKIN_REASON_ENABLED=True,
    SMS_INBOUND_WEBHOOK_SECRET='secret',
    AZURE_COMMUNICATION_SMS_FROM='+15555550100',
)
@patch('barcodes.texts.run_in_background', side_effect=lambda job, *args: job(*args))
@patch('clients.notifications._sms_client')
class CheckInTextTests(TestCase):
    """No real texts: the Azure client is always a stand-in here."""

    def setUp(self):
        cache.clear()
        self.person = make_client()
        self.kiosk = APIClient()

    def scan(self, person=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.kiosk.post(SCAN_URL, {'code': (person or self.person).barcode.code}, format='json')

    def reply(self, message, phone='+14155550101'):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.kiosk.post(
                '/api/sms/inbound/?token=secret', {'from': phone, 'message': message}, format='json',
            )
        self.assertEqual(response.status_code, 200)

    def works(self, sms):
        sms.return_value.send.return_value = [SimpleNamespace(successful=True, message_id='m1')]
        return sms.return_value.send

    def test_scan_asks_once_and_the_reply_lands_on_the_visit(self, sms, _background):
        send = self.works(sms)
        self.assertTrue(self.scan().data['texted'])
        self.assertFalse(self.scan().data['texted'])
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs['to'], ['+14155550101'])
        self.assertEqual(
            send.call_args.kwargs['message'],
            "Hi Test, you're checked in at MHH. What are you here for? "
            'Reply with: class, resume help, job search, paperwork, or something else. Reply STOP to opt out.',
        )
        self.reply('Resume help')
        self.reply('Thanks!')
        self.assertEqual(
            CaseNote.objects.get().content,
            'Checked in by scanning their barcode.\nWhy they came in (by text): Resume help',
        )

    def test_first_answer_gets_one_confirmation_with_the_jobs_link(self, sms, _background):
        send = self.works(sms)
        self.scan()
        self.reply('Resume help')
        self.reply('Thanks!')
        self.assertEqual(send.call_count, 2)
        self.assertEqual(send.call_args.kwargs['to'], ['+14155550101'])
        self.assertEqual(
            send.call_args.kwargs['message'],
            "Thanks, Test! You're in line, and staff will be with you soon.\n"
            'While you wait, browse jobs and programs:\nhttps://missionhiringhall.org/jobseekers/\n'
            'No need to reply. Reply STOP to opt out.',
        )

    def test_no_confirmation_after_stop_or_without_a_scan(self, sms, _background):
        send = self.works(sms)
        self.reply('Hello')
        send.assert_not_called()
        self.scan()
        self.reply('STOP')
        send.assert_called_once()

    def test_answer_is_saved_when_the_confirmation_fails(self, sms, _background):
        self.works(sms)
        self.scan()
        sms.side_effect = RuntimeError('down')
        self.reply('Class')
        self.assertIn('Class', CaseNote.objects.get().content)

    def test_shared_phone_puts_the_reply_on_whoever_scanned(self, sms, _background):
        self.works(sms)
        make_client('Sibling')
        self.scan()
        self.reply('Orientation')
        self.assertIn('Orientation', CaseNote.objects.get(client=self.person).content)

    def test_stop_and_late_replies_are_not_a_reason(self, sms, _background):
        self.works(sms)
        self.scan()
        self.reply('STOP')
        self.person.text_messages.filter(direction='outbound').update(
            created_at=timezone.now() - timedelta(hours=5))
        self.reply('See you next week')
        self.assertEqual(CaseNote.objects.get().content, 'Checked in by scanning their barcode.')

    def test_nobody_is_texted_when_off_opted_out_or_without_a_phone(self, sms, _background):
        with override_settings(SMS_CHECKIN_REASON_ENABLED=False):
            self.assertFalse(self.scan().data['texted'])
        for change in ({'sms': False}, {'phone': ''}):
            person = make_client('Other')
            Client.objects.filter(pk=person.pk).update(**change)
            self.assertFalse(self.scan(person).data['texted'], change)
        sms.assert_not_called()

    def test_still_checked_in_when_texting_is_down(self, sms, _background):
        sms.side_effect = RuntimeError('down')
        self.assertEqual(self.scan().status_code, 201)
        self.assertEqual(CaseNote.objects.count(), 1)
