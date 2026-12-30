import base64
import io
from datetime import date, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image, ImageDraw
from pypdf import PdfReader
from rest_framework.test import APIClient

from careerclimb.models import ClimbAccount
from clients.models import Client, Document, JobPlacement
from clients.models_classes import ClassEnrollment, ClassSession, ClassTemplate
from clients.models_extensions import ClientTextMessage

from .models import Contact, Credential, Employer, HireForm, Message, PinReset, WorkProfile
from .views import short_name

PASSWORD = 'a long password'


JOB = {
    'title': 'Guard', 'field': 'security', 'kind': 'full', 'pay_min': '27', 'pay_max': '', 'pay_per': 'hour',
    'area': 'soma', 'hours': {'fri': [['20:00', '04:00']]},
}


class ProfileTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = Client.objects.create(
            first_name='Marcus', last_name='Tester', phone='4155550101', email='m@example.org', gender='M')
        self.pin = ClimbAccount(client=self.person).new_pin()
        self.client_api = APIClient()
        token = self.client_api.post(
            '/api/climb/login/', {'phone': '415-555-0101', 'pin': self.pin}, format='json').data['token']
        self.client_api.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        User = get_user_model()
        self.admin = User.objects.create_superuser('boss', 'b@example.org', 'x')
        self.staff = User.objects.create_user('case', 'c@example.org', 'x', is_staff=True, role='case_manager')
        self.admin_api, self.staff_api = APIClient(), APIClient()
        self.admin_api.force_login(self.admin)
        self.staff_api.force_login(self.staff)

    def send(self, api, url, data=None, expect=200, method='post'):
        response = getattr(api, method)(f'/api/{url}', data or {}, format='json')
        self.assertEqual(response.status_code, expect, getattr(response, 'data', None))
        return response.data

    def make_profile(self, **extra):
        return self.send(self.client_api, 'profiles/me/', {
            'headline': 'Security guard', 'fields': ['security', 'bad'], 'agree': True, **extra,
        }, method='put')

    def employer(self, email='e@example.org', status='active'):
        row = Employer(company='Bayline', contact_name='Pat', email=email, hiring_for='Guards', status=status)
        row.set_password(PASSWORD)
        row.save()
        api = APIClient()
        if status == 'active':
            token = self.send(api, 'employers/login/', {'email': email, 'password': PASSWORD})['token']
            api.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        return row, api

    def test_nobody_is_listed_until_they_agree(self):
        self.send(self.client_api, 'profiles/me/', {'headline': 'Guard', 'fields': ['security']}, 400, 'put')
        self.assertFalse(WorkProfile.objects.exists())
        profile = self.make_profile()['profile']
        self.assertEqual((profile['status'], profile['fields']), ('open', ['security']))

    def test_employer_sees_no_private_details_until_the_client_shares(self):
        self.make_profile()
        _, api = self.employer()
        home = self.send(api, 'employers/home/', method='get')
        for private in ('Tester', '4155550101', 'm@example.org'):
            self.assertNotIn(private, str(home))
        self.assertEqual(home['people'][0]['name'], 'Marcus T.')
        self.send(api, 'employers/contact/', {'slug': home['people'][0]['slug'], 'message': 'Free tonight?'}, 201)
        self.send(api, 'employers/contact/', {'slug': home['people'][0]['slug'], 'message': 'Again'}, 201)
        self.assertEqual(Contact.objects.count(), 1)
        self.assertEqual(self.send(api, 'employers/home/', method='get')['contacts'][0]['phone'], '')
        contact = self.send(self.client_api, 'profiles/me/', method='get')['contacts'][0]
        self.send(self.client_api, 'profiles/me/share/', {'contact': contact['id']})
        self.assertEqual(self.send(api, 'employers/home/', method='get')['contacts'][0]['phone'], '4155550101')

    def test_listing_ends_after_three_weeks(self):
        slug = self.make_profile()['profile']['slug']
        _, api = self.employer()
        self.send(api, f'profiles/card/{slug}/', method='get')
        WorkProfile.objects.update(open_until=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.send(api, 'employers/home/', method='get')['people'], [])
        self.send(api, f'profiles/card/{slug}/', expect=404, method='get')
        self.send(api, 'employers/contact/', {'slug': slug, 'message': 'Hi'}, 404)
        self.assertEqual(self.send(self.client_api, 'profiles/me/', method='get')['profile']['status'], 'off')
        self.send(self.client_api, 'profiles/me/status/', {'status': 'open'})
        self.assertEqual(len(self.send(api, 'employers/home/', method='get')['people']), 1)

    def test_employer_login_opens_nothing_else(self):
        _, api = self.employer()
        for url in ('clients/', 'case-notes/', 'staff/profiles/', 'staff/clients/', 'profiles/me/',
                    f'staff/clients/{self.person.pk}/credentials/'):
            self.assertIn(api.get(f'/api/{url}').status_code, (401, 403), url)
        self.send(self.client_api, 'employers/home/', expect=401, method='get')
        self.send(APIClient(), 'employers/home/', expect=401, method='get')

    def test_employer_must_be_approved_and_paid(self):
        api = APIClient()
        ask = {'company': 'New Co', 'contact_name': 'Pat', 'phone': '4155550199', 'hiring_for': 'Cooks',
               'email': 'New@Example.org', 'password': PASSWORD}
        self.send(api, 'employers/request/', {**ask, 'password': 'short'}, 400)
        first = self.send(api, 'employers/request/', ask, 201)
        self.assertEqual(self.send(api, 'employers/request/', {**ask, 'company': 'Other'}, 201), first)
        row = Employer.objects.get()
        self.assertEqual(row.company, 'New Co')
        login, url = {'email': 'new@example.org', 'password': PASSWORD}, f'staff/profiles/employers/{row.pk}/'
        self.send(api, 'employers/login/', login, 403)
        self.send(self.staff_api, url, {'action': 'approve'}, 403)
        self.send(self.admin_api, url, {'action': 'paid'}, 409)
        self.send(self.admin_api, url, {'action': 'approve'})
        self.send(api, 'employers/login/', login, 403)
        self.send(self.admin_api, url, {'action': 'paid'})
        token = self.send(api, 'employers/login/', login)['token']
        api.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        self.send(api, 'employers/home/', method='get')
        self.send(self.admin_api, url, {'action': 'decline'})
        self.send(api, 'employers/home/', expect=401, method='get')

    def test_wrong_passwords_lock_the_account(self):
        self.employer()
        api = APIClient()
        for _ in range(5):
            self.send(api, 'employers/login/', {'email': 'e@example.org', 'password': 'nope'}, 400)
        locked = self.send(api, 'employers/login/', {'email': 'e@example.org', 'password': PASSWORD}, 400)
        unknown = self.send(api, 'employers/login/', {'email': 'nobody@example.org', 'password': PASSWORD}, 400)
        self.assertEqual(locked, unknown)

    def test_unfinished_work_never_drops_off_the_staff_list(self):
        self.make_profile()
        row, _ = self.employer()
        now = timezone.now()

        def form(days_ago, **extra):
            contact = Contact.objects.create(client=self.person, employer=row, source='applied', status='hired')
            return HireForm.objects.create(
                contact=contact, job_title='Guard', start_date=date(2027, 1, 4), hourly_wage=27, weekly_hours=40,
                benefits=True, unemployment_insurance=False, signer_name='Pat',
                signed_at=now - timedelta(days=days_ago), **extra)

        unsigned, unrecorded = form(900), form(800, provider_signed_at=now)
        for _ in range(101):
            form(1, provider_signed_at=now, placement=JobPlacement.objects.create(
                client=self.person, employer='Bayline', work_type='full_time', job_title='Guard', start_date=date(2027, 1, 4)))
        old = Contact.objects.create(client=self.person, employer=row, source='applied')
        Contact.objects.filter(pk=old.pk).update(created_at=now - timedelta(days=900))
        Contact.objects.bulk_create(
            Contact(client=self.person, employer=row, source='applied', status='closed') for _ in range(300))
        asked = Employer.objects.create(company='Old', contact_name='P', email='old@example.org', hiring_for='x')
        Employer.objects.filter(pk=asked.pk).update(created_at=now - timedelta(days=900))
        Employer.objects.bulk_create(
            Employer(company='B', contact_name='P', email=f'{n}@example.org', hiring_for='x', status='active') for n in range(300))
        data = self.send(self.staff_api, 'staff/profiles/', method='get')
        self.assertEqual([f['id'] for f in data['hire_forms'][:2]], [unrecorded.pk, unsigned.pk])
        self.assertEqual(len(data['hire_forms']), 102)  # finished ones are still limited to 100
        self.assertEqual((data['contacts'][0]['id'], len(data['contacts'])), (old.pk, 301))
        self.assertIn(asked.pk, [e['id'] for e in data['employers']])

    def test_apply_is_tracked_once(self):
        row, api = self.employer()
        job = self.send(api, 'employers/jobs/', JOB, 201)
        self.send(self.client_api, 'profiles/me/apply/', {'job': job['id']}, 400)
        self.make_profile()
        self.send(self.client_api, 'profiles/me/apply/', {'job': job['id']})
        self.assertTrue(self.send(self.client_api, 'profiles/me/apply/', {'job': job['id']})['jobs'][0]['applied'])
        contact = Contact.objects.get()
        self.send(self.staff_api, f'staff/profiles/contacts/{contact.pk}/', {'status': 'interview'})
        tracking = self.send(self.staff_api, 'staff/profiles/', method='get')
        self.assertEqual(tracking['counts'], {'applied': 1, 'employer': 0, 'interview': 1, 'hired': 0})
        self.assertFalse(tracking['can_approve'])
        _, other = self.employer('other@example.org')
        self.send(other, f'employers/jobs/{job["id"]}/close/', expect=404)
        self.assertEqual(self.send(other, 'employers/home/', method='get')['contacts'], [])
        Employer.objects.filter(pk=row.pk).update(status='declined')
        self.assertEqual(self.send(self.client_api, 'profiles/me/', method='get')['jobs'], [])

    def test_only_staff_can_verify_and_expired_ones_disappear(self):
        Document.objects.create(client=self.person, title='Guard Card', doc_type='certificate', uploaded_by='x')
        self.make_profile()
        url = f'staff/clients/{self.person.pk}/credentials/'
        self.assertEqual(self.send(self.staff_api, url, method='get')['evidence'][0]['name'], 'Guard Card')
        self.send(self.client_api, url, {'name': 'Fake'}, 403)
        _, api = self.employer()
        self.assertEqual(self.send(api, 'employers/home/', method='get')['people'][0]['credentials'], [])
        self.send(self.staff_api, url, {'name': 'Guard Card', 'expires_on': '2026-99-99'}, 400)
        data = self.send(self.staff_api, url, {'name': 'Guard Card'})
        self.assertEqual((data['evidence'], Credential.objects.get().verified_by), ([], self.staff))
        self.assertEqual(
            self.send(api, 'employers/home/', method='get')['people'][0]['credentials'][0]['name'], 'Guard Card')
        Credential.objects.update(expires_on=timezone.localdate() - timedelta(days=1))
        self.assertEqual(self.send(api, 'employers/home/', method='get')['people'][0]['credentials'], [])

    def test_classes_they_attended_are_evidence(self):
        for name, category in (('Guard Card class', 'other'), ('Orientation', 'orientation')):
            session = ClassSession.objects.create(
                template=ClassTemplate.objects.create(
                    name=name, category=category, start_time='09:00', end_time='12:00'),
                session_date=date(2026, 12, 3), start_time='09:00', end_time='12:00')
            ClassEnrollment.objects.create(session=session, client=self.person, status='attended')
        data = self.send(self.staff_api, f'staff/clients/{self.person.pk}/credentials/', method='get')
        self.assertEqual(data['evidence'], [{'name': 'Guard Card class', 'why': 'Attended class on Dec 3, 2026'}])

    def test_client_downloads_their_own_certificates(self):
        self.make_profile()
        url = f'/api/staff/clients/{self.person.pk}/credentials/'
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            for name in ('Guard Card', 'OSHA 10'):
                file = SimpleUploadedFile('scan.pdf', f'%PDF-1.4 {name}'.encode(), 'application/pdf')
                self.assertEqual(self.staff_api.post(url, {'name': name, 'file': file}).status_code, 200)
            bad = SimpleUploadedFile('page.html', b'<script>', 'text/html')
            self.assertEqual(self.staff_api.post(url, {'name': 'Bad', 'file': bad}).status_code, 400)
            self.assertEqual(Document.objects.filter(doc_type='certificate').count(), 2)  # neither replaced the other
            self.send(self.staff_api, url.removeprefix('/api/'), {'name': 'Guard Card', 'issuer': 'BSIS'})  # keeps its file
            rows = self.send(self.client_api, 'profiles/me/', method='get')['credentials']
            self.assertEqual([(row['name'], row['has_file']) for row in rows], [('Guard Card', True), ('OSHA 10', True)])
            path = f"/api/profiles/me/credentials/{rows[0]['id']}/file/"
            response = self.client_api.get(path)
            self.assertEqual(response.content, b'%PDF-1.4 Guard Card')
            self.assertEqual(response['Content-Disposition'], 'attachment; filename="guard-card.pdf"')

            other = Client.objects.create(first_name='Other', last_name='Person', phone='4155550102', gender='F')
            pin = ClimbAccount(client=other).new_pin()
            token = self.send(APIClient(), 'climb/login/', {'phone': other.phone, 'pin': pin})['token']
            stranger = APIClient()
            stranger.credentials(HTTP_AUTHORIZATION=f'Token {token}')
            self.assertEqual(stranger.get(path).status_code, 404)
            _, employer = self.employer()
            self.assertEqual(employer.get(path).status_code, 401)
            seen = self.send(employer, 'employers/home/', method='get')['people'][0]['credentials'][0]
            self.assertNotIn('has_file', seen)

    def test_staff_can_attach_a_certificate_already_on_file(self):
        url = f'staff/clients/{self.person.pk}/credentials/'
        row = Document.objects.create(client=self.person, title='Scan 1', doc_type='certificate', uploaded_by='x')
        private = Document.objects.create(client=self.person, title='ID', doc_type='id', uploaded_by='x')
        self.assertEqual(self.send(self.staff_api, url, method='get')['evidence'][0]['document'], row.pk)
        for wrong in (str(private.pk), 'x', '999999'):
            self.send(self.staff_api, url, {'name': 'Guard Card', 'document': wrong}, 400)
        data = self.send(self.staff_api, url, {'name': 'Guard Card', 'document': str(row.pk)})
        self.assertEqual((Credential.objects.get().document, data['evidence']), (row, []))

    def test_hired_then_proof_reaches_staff(self):
        self.make_profile()

        def upload(name='offer.pdf'):
            return self.client_api.post(
                '/api/profiles/me/proof/', {'file': SimpleUploadedFile(name, b'data')}, format='multipart')

        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.assertEqual(upload().status_code, 400)
            self.send(self.client_api, 'profiles/me/status/', {'status': 'hired'})
            self.assertEqual(upload('bad.exe').status_code, 400)
            earlier = Document.objects.create(
                client=self.person, title='Earlier job', doc_type='employment_proof', uploaded_by='x')
            self.assertEqual(upload().status_code, 200)
        self.assertEqual(Document.objects.filter(doc_type='employment_proof').count(), 2)
        earlier.refresh_from_db()
        self.assertEqual((earlier.title, earlier.uploaded_by), ('Earlier job', 'x'))
        tracking = self.send(self.staff_api, 'staff/profiles/', method='get')
        self.assertIsNotNone(tracking['hired'][0]['proof_at'])
        self.assertEqual(tracking['counts']['hired'], 1)

    def test_event_request_and_booking(self):
        _, api = self.employer()
        ask = {'kind': 'fair', 'need': '6 guards', 'date': str(timezone.localdate() + timedelta(days=30))}
        self.send(api, 'employers/events/', {**ask, 'date': '2020-01-01'}, 400)
        event = self.send(api, 'employers/events/', ask, 201)
        self.send(self.staff_api, f'staff/profiles/events/{event["id"]}/', {'status': 'booked'}, 403)
        self.send(self.admin_api, f'staff/profiles/events/{event["id"]}/', {'status': 'booked'})
        self.assertEqual(self.send(api, 'employers/home/', method='get')['events'][0]['status'], 'booked')

    HIRE = {
        'address': '100 Example St', 'city': 'San Francisco', 'state': 'ca', 'zip_code': '94103',
        'job_title': 'Guard', 'start_date': '2027-01-04', 'duties': 'Patrol', 'hourly_wage': '$27', 'weekly_hours': 40,
        'employment_type': 'unsubsidized', 'category': 'regular', 'benefits': True, 'unemployment_insurance': False,
        'signer_name': 'Pat Example', 'sign_typed': True,
    }

    def signature(self, blank=False):
        image = Image.new('RGBA', (300, 100))
        if not blank:
            ImageDraw.Draw(image).line([(10, 80), (200, 20)], fill='black', width=4)
        out = io.BytesIO()
        image.save(out, 'PNG')
        return 'data:image/png;base64,' + base64.b64encode(out.getvalue()).decode()

    def hire(self):
        """An employer who heard from Marcus, and the address of their hire form."""
        self.make_profile()
        _, api = self.employer()
        job = self.send(api, 'employers/jobs/', JOB, 201)
        self.send(self.client_api, 'profiles/me/apply/', {'job': job['id']})
        return api, f'employers/contacts/{Contact.objects.latest("pk").pk}/hire-form/'

    def pdf_text(self, api, url):
        response = api.get(f'/api/{url}')
        self.assertEqual(response.status_code, 200)
        return PdfReader(io.BytesIO(response.content)).pages[0].extract_text()

    def test_hire_form_is_signed_by_both_and_filed(self):
        api, url = self.hire()
        self.send(api, url, {**self.HIRE, 'sign_typed': False, 'signature': self.signature()})
        form = HireForm.objects.get()
        self.assertEqual((form.state, str(form.hourly_wage), Contact.objects.get().status), ('CA', '27.00', 'hired'))
        self.assertEqual(self.send(api, 'employers/home/', method='get')['last_address']['city'], 'San Francisco')
        page = self.pdf_text(self.staff_api, f'staff/hire-forms/{form.pk}/pdf/')
        for expected in ('Marcus Tester', 'Bayline', '100 Example St', '94103', '01/04/2027', 'Patrol', '27.00'):
            self.assertIn(expected, page)
        self.send(self.client_api, 'profiles/me/status/', {'status': 'hired'})
        sign = f'staff/hire-forms/{form.pk}/sign/'
        shown = self.staff_api.get('/api/staff/profiles/').json()['hire_forms'][0]
        mine = {'signer_name': 'Case Manager', 'sign_typed': True, 'signed_at': shown['signed_at']}
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.send(api, sign, mine, 403)
            self.send(self.staff_api, sign, {**mine, 'signed_at': 'older'}, 409)
            self.send(self.staff_api, sign, mine)
            self.send(self.staff_api, sign, mine, 409)
            document = Document.objects.get()
            with document.file.open() as saved:
                filed = PdfReader(io.BytesIO(saved.read()))
            self.assertIn('Mission Hiring Hall, Case Manager', filed.pages[0].extract_text())
            self.assertFalse(filed.get_fields())
        self.assertEqual((document.doc_type, document.client), ('cb_emp_edu_verify', self.person))
        self.assertIsNotNone(WorkProfile.objects.get().proof_at)
        self.send(api, url, self.HIRE, 409)

    def test_a_signed_hire_becomes_a_placement_once(self):
        api, url = self.hire()
        self.send(api, url, self.HIRE)
        form = HireForm.objects.get()
        place, full = f'staff/hire-forms/{form.pk}/placement/', {'work_type': 'full_time'}
        self.send(self.staff_api, place, full, 409)
        HireForm.objects.update(provider_signed_at=timezone.now(), provider_name='Case Manager')
        for outsider in (api, self.client_api):
            self.assertIn(outsider.post(f'/api/{place}', full, format='json').status_code, (401, 403))
        self.send(self.staff_api, place, {'work_type': 'x'}, 400)
        self.assertFalse(JobPlacement.objects.exists())
        self.send(self.staff_api, place, full)
        self.send(self.staff_api, place, full, 409)
        row = JobPlacement.objects.get()
        self.assertEqual((row.client, row.employer, row.work_type, row.job_title, row.hourly_rate, row.start_date),
                         (self.person, 'Bayline', 'full_time', form.job_title, form.hourly_wage, form.start_date))
        self.assertTrue(self.send(self.staff_api, 'staff/profiles/', method='get')['hire_forms'][0]['recorded'])
        shown = self.send(self.staff_api, f'staff/clients/{self.person.pk}/hiring/', method='get')
        self.assertEqual(shown['contacts'][0]['hire_form'], 'recorded')
        self.send(self.staff_api, 'staff/hire-forms/999999/placement/', full, 404)

    def test_hire_form_checks_every_answer(self):
        api, url = self.hire()
        for wrong in (
            {'address': ''}, {'duties': 'x' * 121}, {'state': 'California'}, {'start_date': '2027-13-01'},
            {'hourly_wage': 'NaN'}, {'hourly_wage': 0}, {'weekly_hours': 200}, {'employment_type': 'x'},
            {'category': 'other'}, {'benefits': 'yes'}, {'signer_name': ' '}, {'sign_typed': False},
            {'sign_typed': False, 'signature': self.signature(blank=True)},
            {'sign_typed': False, 'signature': 'data:image/png;base64,AAAA'},
        ):
            self.send(api, url, {**self.HIRE, **wrong}, 400)
        self.assertFalse(HireForm.objects.exists())

    def test_hire_form_is_private_to_that_employer(self):
        api, url = self.hire()
        self.send(api, url, self.HIRE)
        pdf = f'employers/hire-forms/{HireForm.objects.get().pk}/pdf/'
        self.pdf_text(api, pdf)
        _, other = self.employer('other@example.org')
        self.send(other, url, self.HIRE, 404)
        self.send(other, pdf, expect=404, method='get')
        self.assertEqual(APIClient().get(f'/api/{pdf}').status_code, 401)
        Contact.objects.update(shared=False)
        self.send(api, url, self.HIRE, 400)

    def talk(self):
        slug = self.make_profile()['profile']['slug']
        _, api = self.employer()
        self.send(api, 'employers/contact/', {'slug': slug, 'message': 'Free tonight?'}, 201)
        pk = Contact.objects.get().pk
        return slug, api, f'profiles/me/contacts/{pk}/messages/', f'employers/contacts/{pk}/messages/'

    def test_both_sides_can_talk_before_sharing_a_phone_number(self):
        _, api, mine, theirs = self.talk()

        def unread(who, url):
            return self.send(who, url, method='get')['contacts'][0]['unread']

        self.assertTrue(unread(self.client_api, 'profiles/me/'))
        self.assertEqual(self.send(self.client_api, mine, method='get')['messages'][0]['body'], 'Free tonight?')
        self.assertFalse(unread(self.client_api, 'profiles/me/'))
        self.send(self.client_api, mine, {'body': ' '}, 400)
        self.send(self.client_api, mine, {'body': 'What does it pay?'})
        self.assertTrue(unread(api, 'employers/home/'))
        thread = self.send(api, theirs, {'body': '$27'})
        self.assertEqual([m['sender'] for m in thread['messages']], ['employer', 'client', 'employer'])
        contact = self.send(api, 'employers/home/', method='get')['contacts'][0]
        self.assertEqual((contact['phone'], contact['name'], contact['status']), ('', 'Marcus T.', 'talking'))
        staff = f'staff/profiles/contacts/{contact["id"]}/messages/'
        self.assertEqual(len(self.send(self.staff_api, staff, method='get')['messages']), 3)
        self.assertEqual(self.send(self.staff_api, 'staff/profiles/', method='get')['contacts'][0]['message_count'], 3)

    def test_conversations_are_private(self):
        _, api, mine, theirs = self.talk()
        _, other = self.employer('other@example.org')
        self.send(other, theirs, expect=404, method='get')
        self.send(other, theirs, {'body': 'Hi'}, 404)
        self.send(other, theirs, {'end': True}, 404)
        self.send(api, mine, expect=401, method='get')
        self.send(api, theirs.replace('employers/', 'staff/profiles/'), expect=403, method='get')
        self.assertEqual(Message.objects.count(), 1)

    def test_ending_a_conversation_and_limits(self):
        slug, api, mine, theirs = self.talk()
        for _ in range(4):
            self.send(api, theirs, {'body': 'Hello?'})
        self.send(api, theirs, {'body': 'Hello?'}, 400)
        self.send(api, 'employers/contact/', {'slug': slug, 'message': 'Hello?'}, 400)
        self.send(self.client_api, mine, {'body': 'Sorry, no'})
        self.assertEqual(self.send(self.client_api, mine, {'end': True})['ended_by'], 'client')
        self.send(api, theirs, {'body': 'Wait'}, 400)
        self.send(api, 'employers/contact/', {'slug': slug, 'message': 'Wait'}, 400)
        self.send(self.client_api, mine, {'body': 'Oh'}, 400)
        self.assertEqual(self.send(api, theirs, {'end': True})['ended_by'], 'client')

    def test_nobody_can_write_to_an_employer_who_was_turned_off(self):
        _, api, mine, theirs = self.talk()
        Employer.objects.update(status='declined')
        self.send(self.client_api, mine, {'body': 'Hi'}, 400)
        self.send(api, theirs, {'body': 'Hi'}, 401)

    def test_profile_sections_save_one_at_a_time(self):
        self.send(self.client_api, 'profiles/me/', {'fields': ['security'], 'agree': True}, 400, 'put')
        self.make_profile()
        job = {'title': 'Guard', 'company': 'Mall', 'start': '2020-01', 'end': '2022-05', 'details': 'Nights'}
        now = {'title': 'Lead', 'company': 'Pier', 'start': '2022-06', 'end': ''}
        for section in (
            {'about': 'Calm under pressure'}, {'experience': [job, now]}, {'skills': ['CPR', 'cpr', ' Radio  use ']},
            {'hours': {'fri': [['20:00', '04:00']], 'xyz': [['1', '2']]}}, {'color': 'nope'},
            {'education': [{'school': 'City College', 'year': '2019'}]},
        ):
            profile = self.send(self.client_api, 'profiles/me/', section, method='put')['profile']
        self.assertEqual(profile['headline'], 'Security guard')
        self.assertEqual([row['title'] for row in profile['experience']], ['Lead', 'Guard'])
        self.assertEqual((profile['skills'], profile['color']), (['CPR', 'Radio use'], 'orange'))
        self.assertEqual(profile['hours'], {'fri': [['20:00', '04:00']]})
        for wrong in (
            {'headline': ' '}, {'fields': []}, {'hours': {'fri': [['8pm', '4am']]}}, {'hours': {'fri': [['08:00']]}},
            {'hours': []}, {'experience': [{'title': 'x'}]}, {'experience': [{**job, 'end': '2019-01'}]},
            {'experience': [{**job, 'start': 'May'}]}, {'experience': ['x']}, {'education': [{'school': ''}]},
            {'education': [{'school': 'x', 'year': '20'}]}, {'skills': [str(n) for n in range(21)]}, {'skills': 'CPR'},
        ):
            self.send(self.client_api, 'profiles/me/', wrong, 400, 'put')
        _, api = self.employer()
        page = self.send(api, f'employers/people/{profile["slug"]}/', method='get')
        self.assertEqual((page['about'], page['name'], page['contact']), ('Calm under pressure', 'Marcus T.', None))
        preview = self.send(self.client_api, 'profiles/me/preview/', method='get')
        self.assertEqual({**preview, 'contact': None}, page)

    def upload(self, url, name, data):
        return self.client_api.post(f'/api/{url}', {'file': SimpleUploadedFile(name, data)}, format='multipart')

    def test_photo_is_shrunk_and_loses_its_hidden_location(self):
        url = 'profiles/me/photo/'
        image, raw = Image.new('RGB', (900, 600), 'red'), io.BytesIO()
        exif = Image.Exif()
        exif[0x010E] = 'secret place'
        image.save(raw, 'JPEG', exif=exif)
        self.assertEqual(self.upload(url, 'me.jpg', raw.getvalue()).status_code, 400)
        slug = self.make_profile()['profile']['slug']
        self.assertEqual(self.upload(url, 'me.jpg', b'<svg onload=1>').status_code, 400)
        self.assertEqual(self.upload(url, 'me.jpg', raw.getvalue()).status_code, 200)
        shown = APIClient().get(f'/api/profiles/card/{slug}/photo/')
        self.assertEqual(shown['Content-Type'], 'image/jpeg')
        self.assertEqual(Image.open(io.BytesIO(shown.content)).size, (480, 480))
        self.assertNotIn(b'secret place', shown.content)
        self.send(self.client_api, 'profiles/me/status/', {'status': 'off'})
        self.assertEqual(APIClient().get(f'/api/profiles/card/{slug}/photo/').status_code, 404)
        self.assertEqual(self.send(self.client_api, url, method='delete')['profile']['photo'], '')

    def test_resume_is_theirs_and_employers_need_permission(self):
        slug = self.make_profile()['profile']['slug']
        _, api = self.employer()
        mine, theirs = 'profiles/me/resume/', f'employers/people/{slug}/resume/'
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            self.send(self.client_api, mine, expect=404, method='get')
            self.assertEqual(self.upload(mine, 'cv.exe', b'x').status_code, 400)
            self.assertTrue(self.upload(mine, 'cv.pdf', b'%PDF-1.4 hello').data['has_resume'])
            self.assertEqual(self.client_api.get(f'/api/{mine}').content, b'%PDF-1.4 hello')
            self.send(api, theirs, expect=404, method='get')
            self.assertFalse(self.send(api, f'employers/people/{slug}/', method='get')['has_resume'])
            self.send(self.client_api, 'profiles/me/', {'show_resume': True}, method='put')
            self.assertTrue(self.send(api, f'employers/people/{slug}/', method='get')['has_resume'])
            self.assertEqual(api.get(f'/api/{theirs}')['Content-Type'], 'application/pdf')
            self.assertFalse(self.send(APIClient(), f'profiles/card/{slug}/', method='get')['has_resume'])
            self.send(APIClient(), theirs, expect=401, method='get')
            # A page dressed up as a PDF must not open as a page.
            self.upload(mine, 'cv.pdf', b'<html><script>1</script>')
            self.assertEqual(api.get(f'/api/{theirs}')['Content-Type'], 'application/octet-stream')
        self.assertEqual(Document.objects.get().doc_type, 'resume')

    def test_employers_keep_seeing_people_who_applied(self):
        api, _ = self.hire()
        slug = WorkProfile.objects.get().slug
        self.send(self.client_api, 'profiles/me/status/', {'status': 'off'})
        page = self.send(api, f'employers/people/{slug}/', method='get')
        self.assertEqual(page['name'], Client.objects.get().full_name)
        self.assertEqual(page['phone'], Client.objects.get().phone)
        self.assertEqual(len(page['applied']), 1)
        self.assertEqual(self.send(api, 'employers/home/', method='get')['contacts'][0]['profile']['slug'], slug)
        _, other = self.employer('other@example.org')
        self.send(other, f'employers/people/{slug}/', expect=404, method='get')
        self.send(self.client_api, 'profiles/me/status/', {'status': 'open'})
        page = self.send(other, f'employers/people/{slug}/', method='get')
        self.assertNotIn('phone', page)
        self.assertNotIn('applied', page)
        self.assertEqual(page['name'], short_name(Client.objects.get()))

    def test_a_busy_office_is_not_locked_out(self):
        self.make_profile()
        for _ in range(80):
            self.send(self.client_api, 'profiles/me/', method='get')

    def test_job_posts_are_saved_in_parts(self):
        _, api = self.employer()
        def post(expect=201, **changes):
            return self.send(api, 'employers/jobs/', {**JOB, **changes}, expect)
        job = post(pay_max='29.50', address='1 Example St', details='Bring boots.')
        self.assertEqual((job['pay'], job['hourly']), ('$27 to $29.50 an hour', 29.5))
        self.assertEqual((job['area_label'], job['kind_label']), ('SoMa and Mission Bay', 'Full time'))
        year = post(pay_min='62,400', pay_per='year')
        self.assertEqual((year['pay'], year['hourly']), ('$62,400 a year', 30.0))
        for bad in ({'title': ' '}, {'field': 'x'}, {'kind': None}, {'area': []}, {'hours': {}}, {'hours': 'x'},
                    {'pay_min': ''}, {'pay_min': 'NaN'}, {'pay_min': 'Infinity'}, {'pay_min': '62400'}, {'pay_min': '27', 'pay_per': 'year'},
                    {'pay_max': '20'}, {'pay_per': 'day'}):
            post(400, **bad)
        self.make_profile()
        mine = self.send(self.client_api, 'profiles/me/', method='get')
        self.assertEqual([row['hours'] for row in mine['jobs']], [JOB['hours']] * 2)
        self.assertIn(['soma', 'SoMa and Mission Bay'], [list(x) for x in mine['job_choices']['areas']])

    def test_a_new_profile_starts_from_the_mhh_record(self):
        def page():
            return self.send(self.client_api, 'profiles/me/', method='get')
        self.person.training_interest, self.person.language = 'capsa', 'es'
        self.person.save()
        # Asking about a program is not the same as finishing it.
        self.assertEqual(page()['suggested']['education'], [])
        self.person.program_completed_date = date(2025, 5, 20)
        self.person.save()
        JobPlacement.objects.create(
            client=self.person, employer='Example Builders', job_title='Project assistant',
            work_type='full_time', start_date=date(2025, 7, 1), notes='private note')
        found = page()['suggested']
        self.assertEqual(found['fields'], ['construction', 'office'])
        self.assertEqual(found['education'][0]['year'], '2025')
        self.assertEqual(found['experience'][0]['start'], '2025-07')
        self.assertEqual(found['languages'], ['Spanish'])
        self.assertNotIn('private note', str(found))
        self.assertFalse(WorkProfile.objects.exists())
        saved = self.make_profile(education=found['education'], experience=found['experience'], languages=[])
        self.assertIsNone(saved['suggested'])
        self.assertEqual(saved['profile']['experience'], found['experience'])
        self.assertEqual(saved['profile']['languages'], [])

    def test_some_programs_are_never_suggested(self):
        self.person.training_interest, self.person.program_completed_date = 'pit_stop', date(2025, 5, 20)
        self.person.save()
        found = self.send(self.client_api, 'profiles/me/', method='get')['suggested']
        self.assertEqual((found['headline'], found['education'], found['fields']), ('', [], []))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', EMPLOYER_ALERT_EMAIL='info@example.org')
    def test_mhh_is_emailed_about_employers(self):
        ask = {'company': 'New\nCo', 'contact_name': 'Pat', 'phone': '4155550199', 'hiring_for': 'Cooks',
               'email': 'new@example.org', 'password': PASSWORD}
        for _ in range(2):
            self.send(APIClient(), 'employers/request/', ask, 201)
        self.assertEqual([m.subject for m in mail.outbox], ['New employer request: New Co'])
        self.assertEqual((mail.outbox[0].to, mail.outbox[0].reply_to), (['info@example.org'], ['new@example.org']))
        self.assertNotIn(PASSWORD, mail.outbox[0].body)
        row = Employer.objects.get()
        for action in ('approve', 'paid'):
            self.send(self.admin_api, f'staff/profiles/employers/{row.pk}/', {'action': action})
        _, api = self.employer()
        self.send(api, 'employers/events/', {'kind': 'fair', 'date': '2099-03-05', 'need': '6 guards'}, 201)
        self.assertEqual([m.subject.split(':')[0] for m in mail.outbox[1:]], [
            'Employer approved, payment needed', 'Employer payment recorded', 'Job fair request'])
        self.assertIn('Thursday, March 5, 2099', mail.outbox[-1].body)

    @override_settings(EMAIL_BACKEND='no.such.Backend', EMAIL_HOST_PASSWORD='x')
    def test_email_trouble_never_blocks_an_employer(self):
        _, api = self.employer()
        with self.assertLogs('profiles.alerts', 'ERROR'):
            self.send(api, 'employers/events/', {'kind': 'fair', 'date': '2099-03-05', 'need': '6 guards'}, 201)

    def test_hiring_activity_is_for_staff_only(self):
        api, _ = self.hire()
        _, other = self.employer('other@example.org')
        self.send(other, 'employers/contact/', {'slug': WorkProfile.objects.get().slug, 'message': 'Free Friday?'}, 201)
        url = f'staff/clients/{self.person.pk}/hiring/'
        rows = self.send(self.staff_api, url, method='get')['contacts']
        self.assertEqual({(row['source'], row['about']) for row in rows}, {('applied', 'Guard'), ('employer', 'Free Friday?')})
        for outsider in (api, other, self.client_api, APIClient()):
            self.assertIn(outsider.get(f'/api/{url}').status_code, (401, 403))
        # Each employer sees one contact: their own.
        for employer in (api, other):
            self.assertEqual(len(self.send(employer, 'employers/home/', method='get')['contacts']), 1)
        self.send(self.staff_api, 'staff/clients/999999/hiring/', expect=404, method='get')

    def pin_code(self, phone='(415) 555-0101'):
        """Ask for a code and return what was texted."""
        with override_settings(AZURE_COMMUNICATION_CONNECTION_STRING='x', AZURE_COMMUNICATION_SMS_FROM='+15555550100'), \
                patch('profiles.views.run_in_background', side_effect=lambda job, *args: job(*args)), \
                patch('profiles.pins.send_phone_text_message', return_value=(True, '')) as texts:
            detail = self.send(APIClient(), 'profiles/pin/code/', {'phone': phone})['detail']
        return detail, [call.args for call in texts.call_args_list]

    def login(self, pin, expect=200):
        return self.send(APIClient(), 'climb/login/', {'phone': '4155550101', 'pin': pin}, expect)

    def test_client_resets_their_pin_by_text(self):
        _, [(phone, message)] = self.pin_code()
        self.assertEqual(phone, self.person.phone)
        self.assertIn("Marcus's MHH PIN", message)
        body = {'phone': '4155550101', 'code': message[:6]}
        result = self.send(APIClient(), 'profiles/pin/reset/', body)
        self.assertRegex(result['pin'], r'^\d{6}$')
        self.login(result['pin'])
        self.login(self.pin, 400)
        self.send(self.client_api, 'profiles/me/', expect=401, method='get')  # signed out by the reset
        fresh = APIClient()
        fresh.credentials(HTTP_AUTHORIZATION=f"Token {result['token']}")
        self.send(fresh, 'profiles/me/', method='get')
        self.send(APIClient(), 'profiles/pin/reset/', body, 400)  # works once
        self.assertFalse(ClientTextMessage.objects.exists())

    def test_reset_never_says_who_is_a_client(self):
        known, sent = self.pin_code()
        unknown, none = self.pin_code('4155559999')
        self.assertEqual((known, len(sent), none), (unknown, 1, []))
        self.person.sms = False
        self.person.save()
        PinReset.objects.all().delete()
        self.assertEqual(self.pin_code(), (known, []))

    def test_reset_code_expires_and_stops_after_five_wrong_tries(self):
        _, [(_, message)] = self.pin_code()
        code = message[:6]
        wrong = '000000' if code != '000000' else '000001'
        PinReset.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.send(APIClient(), 'profiles/pin/reset/', {'phone': '4155550101', 'code': code}, 400)
        PinReset.objects.update(expires_at=timezone.now() + timedelta(minutes=5))
        for _ in range(5):
            self.send(APIClient(), 'profiles/pin/reset/', {'phone': '4155550101', 'code': wrong}, 400)
        self.send(APIClient(), 'profiles/pin/reset/', {'phone': '4155550101', 'code': code}, 400)
        self.login(self.pin)  # the old PIN was never touched

    def test_reset_texts_are_limited(self):
        self.assertEqual(len(self.pin_code()[1]), 1)
        self.assertEqual(len(self.pin_code()[1]), 0)
        for expected in (1, 1, 1, 1, 0):
            PinReset.objects.update(sent_at=timezone.now() - timedelta(minutes=2))
            self.assertEqual(len(self.pin_code()[1]), expected)
        PinReset.objects.update(sent_at=timezone.now() - timedelta(days=2), day_started=timezone.now() - timedelta(days=2))
        self.assertEqual(len(self.pin_code()[1]), 1)

    def test_shared_phone_resets_only_the_person_named_in_the_text(self):
        sister = Client.objects.create(first_name='Ana', last_name='Tester', phone='415-555-0101', gender='F')
        sister_pin = ClimbAccount(client=sister).new_pin()
        _, sent = self.pin_code()
        self.assertEqual(len(sent), 2)
        message = next(message for _, message in sent if "Marcus's" in message)
        self.send(APIClient(), 'profiles/pin/reset/', {'phone': '4155550101', 'code': message[:6]})
        self.login(sister_pin)
        self.login(self.pin, 400)

    def test_reset_says_so_when_texting_is_off(self):
        with override_settings(AZURE_COMMUNICATION_CONNECTION_STRING=''):
            self.send(APIClient(), 'profiles/pin/code/', {'phone': '4155550101'}, 503)
        self.send(APIClient(), 'profiles/pin/code/', {'phone': ''}, 400)

    def test_my_card_shows_only_their_own_visits(self):
        other = Client.objects.create(first_name='Other', last_name='Person', phone='4155550102', gender='F')
        self.person.visits.create(visit_date=timezone.localdate())
        other.visits.create(visit_date=timezone.localdate())
        other.visits.create(visit_date=date(2026, 1, 5))
        visits = self.send(self.client_api, 'profiles/me/card/', method='get')['visits']
        self.assertEqual((visits['total'], visits['months'][0]['count']), (1, 1))

    def test_employers_never_see_visits(self):
        self.person.visits.create(visit_date=timezone.localdate())
        slug = self.make_profile()['profile']['slug']
        _, api = self.employer()
        self.assertNotIn('visits', self.send(api, f'profiles/card/{slug}/', method='get'))
        self.send(api, 'profiles/me/card/', expect=401, method='get')

    def test_their_card_has_a_link_to_their_profile(self):
        with override_settings(DEBUG=False):
            card = self.send(self.client_api, 'profiles/me/card/', method='get')
        self.assertEqual((card['name'], card['apple'], card['google_url'], card['preview']), ('Marcus Tester', False, '', False))
        with override_settings(DEBUG=True):
            self.assertTrue(self.send(self.client_api, 'profiles/me/card/', method='get')['preview'])
        self.assertIn(APIClient().get('/api/profiles/me/card/').status_code, (401, 403))
        staff = f'staff/clients/{self.person.pk}/barcode/'
        self.assertEqual(self.send(self.staff_api, staff, method='get')['profile'], '')
        slug = self.make_profile()['profile']['slug']
        self.assertEqual(self.send(self.staff_api, staff, method='get')['profile'], slug)
        self.assertNotIn(slug, str(self.send(APIClient(), 'card/', {'code': card['code']})))
