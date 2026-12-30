"""Uses throwaway keys made here. Nothing contacts Apple, Google, or a real phone."""
import base64
import hashlib
import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from clients.models import Client
from profiles.models import WorkProfile

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def wallet_settings():
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Test pass')])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(KEY.public_key())
        .serial_number(1).not_valid_before(now).not_valid_after(now + timedelta(days=1)).sign(KEY, hashes.SHA256())
    )
    p12 = pkcs12.serialize_key_and_certificates(b'x', KEY, cert, None, serialization.BestAvailableEncryption(b'pw'))
    pem = KEY.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return {
        'APPLE_WALLET_PASS_TYPE_ID': 'pass.test', 'APPLE_WALLET_TEAM_ID': 'TEAM',
        'APPLE_WALLET_P12_BASE64': base64.b64encode(p12).decode(), 'APPLE_WALLET_P12_PASSWORD': 'pw',
        'GOOGLE_WALLET_ISSUER_ID': '123',
        'GOOGLE_WALLET_KEY_BASE64': base64.b64encode(
            json.dumps({'client_email': 'mhh-wallet-cards@mission-hiring-hall-wallet.iam.gserviceaccount.com', 'private_key': pem}).encode()).decode(),
    }


class CardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = Client.objects.create(
            first_name='Test', last_name='Visitor', phone='4155550101', email='t@example.com', gender='M')
        self.code = self.person.barcode.code
        self.phone = APIClient()

    def card(self, code):
        return self.phone.post('/api/card/', {'code': code}, format='json')

    def test_card_page_shows_their_name_and_no_wallet_until_set_up(self):
        data = self.card(self.code).data
        self.assertEqual(set(data), {'name', 'code', 'apple', 'google_url', 'visits'})
        self.assertEqual(
            [data['name'], data['code'], data['apple'], data['google_url'], data['visits']['total']],
            ['Test Visitor', self.code, False, '', 0])
        self.assertEqual(self.phone.get(f'/api/card/{self.code}/mhh-card.pkpass').status_code, 404)
        for bad in ('', None, 'MHH000', str(self.person.pk)):
            self.assertEqual(self.card(bad).status_code, 404)

    def test_apple_pass(self):
        with override_settings(**wallet_settings()):
            response = self.phone.get(f'/api/card/{self.code}/mhh-card.pkpass')
        self.assertEqual(response['Content-Type'], 'application/vnd.apple.pkpass')
        package = zipfile.ZipFile(io.BytesIO(response.content))
        manifest = json.loads(package.read('manifest.json'))
        self.assertEqual(set(package.namelist()), set(manifest) | {'manifest.json', 'signature'})
        for name, digest in manifest.items():
            self.assertEqual(hashlib.sha1(package.read(name)).hexdigest(), digest)
        card = json.loads(package.read('pass.json'))
        self.assertEqual(card['barcodes'][0]['message'], self.code)
        self.assertEqual(card['generic']['primaryFields'][0]['value'], 'Test Visitor')

    def test_google_link(self):
        with override_settings(**wallet_settings()):
            url = self.card(self.code).data['google_url']
        head, claims, signature = url.removeprefix('https://pay.google.com/gp/v/save/').split('.')

        def raw(part):
            return base64.urlsafe_b64decode(part + '=' * (-len(part) % 4))

        KEY.public_key().verify(raw(signature), f'{head}.{claims}'.encode(), padding.PKCS1v15(), hashes.SHA256())
        self.assertEqual(json.loads(raw(claims))['payload']['genericObjects'][0]['barcode']['value'], self.code)
        self.assertLess(len(url), 1800)

    @override_settings(PUBLIC_APP_BASE_URL='https://app.missionhiringhall.test/')
    def test_wallet_cards_link_to_the_work_profile(self):
        profile = WorkProfile.objects.create(client=self.person, headline='Guard', agreed_at=datetime.now(timezone.utc))
        link = f'https://app.missionhiringhall.test/profiles/#p/{profile.slug}'
        with override_settings(**wallet_settings()):
            package = zipfile.ZipFile(io.BytesIO(self.phone.get(f'/api/card/{self.code}/mhh-card.pkpass').content))
            url = self.card(self.code).data['google_url']
        self.assertEqual(json.loads(package.read('pass.json'))['generic']['backFields'][0]['value'], link)
        claims = url.split('.')[-2]
        saved = json.loads(base64.urlsafe_b64decode(claims + '=' * (-len(claims) % 4)))['payload']['genericObjects'][0]
        self.assertEqual(saved['linksModuleData']['uris'][0]['uri'], link)
        self.assertLess(len(url), 1800)
        with override_settings(**wallet_settings(), PUBLIC_APP_BASE_URL=f'https://{"x" * 150}.test'):
            url = self.card(self.code).data['google_url']
        claims = url.split('.')[-2]
        self.assertNotIn(b'linksModuleData', base64.urlsafe_b64decode(claims + '=' * (-len(claims) % 4)))

    def test_broken_wallet_settings_still_show_the_barcode(self):
        with override_settings(**{**wallet_settings(), 'APPLE_WALLET_P12_BASE64': 'bad', 'GOOGLE_WALLET_KEY_BASE64': 'bad'}):
            self.assertEqual(self.card(self.code).data['google_url'], '')
            self.assertEqual(self.phone.get(f'/api/card/{self.code}/mhh-card.pkpass').status_code, 503)

    @override_settings(AZURE_COMMUNICATION_SMS_FROM='+15555550100', PUBLIC_APP_BASE_URL='https://mhh.test/')
    @patch('clients.notifications._sms_client')
    def test_staff_send_the_link(self, sms):
        url = f'/api/staff/clients/{self.person.pk}/barcode/'
        self.assertIn(self.phone.post(url, {'delivery': 'sms'}, format='json').status_code, (401, 403))
        staff = APIClient()
        staff.force_login(get_user_model().objects.create_user('staff1', password='x', role='counselor'))
        sms.return_value.send.return_value = [SimpleNamespace(successful=True, message_id='m')]
        self.assertEqual(staff.post(url, {'delivery': 'sms'}, format='json').status_code, 200)
        link = f'https://mhh.test/card/?c={self.code}\n'
        self.assertTrue(sms.return_value.send.call_args.kwargs['message'].startswith(link))
        self.assertEqual(staff.post(url, {'delivery': 'email'}, format='json').status_code, 200)
        self.assertIn(link, mail.outbox[0].body)
        self.assertEqual(staff.post(url, {}, format='json').status_code, 400)
        sms.side_effect = RuntimeError('down')
        self.assertEqual(staff.post(url, {'delivery': 'sms'}, format='json').status_code, 400)
