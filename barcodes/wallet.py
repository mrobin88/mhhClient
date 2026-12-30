"""Apple Wallet and Google Wallet versions of a client's barcode. Each is off until its settings are filled in."""
import base64
import hashlib
import io
import json
import time
import zipfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.serialization import pkcs7, pkcs12
from django.conf import settings

from .codes import shown_code

FILES = Path(__file__).parent / 'wallet_files'
IMAGES = ('icon.png', 'icon@2x.png', 'icon@3x.png', 'logo.png', 'logo@2x.png', 'logo@3x.png')
ORGANIZATION = 'Mission Hiring Hall'
HINT = 'Scan this at the front door to check in.'
ADDRESS = '169 11th St., San Francisco, CA 94103'
WEBSITE = 'missionhiringhall.org'
PHONE = '415.626.1919'
# Browsers may cut off a Google Wallet link longer than this.
GOOGLE_LINK_LIMIT = 1800


def apple_ready():
    return bool(
        settings.APPLE_WALLET_PASS_TYPE_ID and settings.APPLE_WALLET_TEAM_ID and settings.APPLE_WALLET_P12_BASE64
    )


def google_ready():
    return bool(settings.GOOGLE_WALLET_ISSUER_ID and settings.GOOGLE_WALLET_KEY_BASE64)


def profile_link(slug):
    """Their public work profile. It only opens while they are open to work."""
    return f"{settings.PUBLIC_APP_BASE_URL.rstrip('/')}/profiles/#p/{slug}" if slug else ''


def apple_pass(name, code, link=''):
    """Return the bytes of a signed .pkpass file."""
    files = {name: (FILES / name).read_bytes() for name in IMAGES}
    files['pass.json'] = json.dumps({
        'formatVersion': 1,
        'passTypeIdentifier': settings.APPLE_WALLET_PASS_TYPE_ID,
        'teamIdentifier': settings.APPLE_WALLET_TEAM_ID,
        'serialNumber': code,
        'organizationName': ORGANIZATION,
        'description': f'{ORGANIZATION} client identification card',
        'backgroundColor': 'rgb(255, 255, 255)',
        'foregroundColor': 'rgb(28, 25, 23)',
        'labelColor': 'rgb(178, 95, 0)',
        'generic': {
            'headerFields': [{'key': 'kind', 'label': 'CLIENT', 'value': 'ID card'}],
            'primaryFields': [{'key': 'name', 'label': 'PARTICIPANT NAME', 'value': name}],
            'secondaryFields': [{'key': 'id', 'label': 'CLIENT ID', 'value': shown_code(code)}],
            'backFields': [
                *([{'key': 'profile', 'label': 'My work profile', 'value': link}] if link else []),
                {'key': 'how', 'label': 'How to use it', 'value': HINT},
                {'key': 'address', 'label': 'Address', 'value': ADDRESS},
                {'key': 'phone', 'label': 'Phone', 'value': PHONE},
                {'key': 'web', 'label': 'Website', 'value': f'https://{WEBSITE}'},
            ],
        },
        'barcodes': [{
            'format': 'PKBarcodeFormatCode128',
            'message': code,
            'messageEncoding': 'iso-8859-1',
            'altText': shown_code(code),
        }],
    }).encode()
    # Apple's format asks for SHA-1 here. The signature below is what protects the pass.
    files['manifest.json'] = json.dumps(
        {name: hashlib.sha1(data).hexdigest() for name, data in files.items()}
    ).encode()
    files['signature'] = _apple_signature(files['manifest.json'])
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, data in files.items():
            package.writestr(name, data)
    return out.getvalue()


def _apple_signature(manifest):
    key, cert, _ = pkcs12.load_key_and_certificates(
        base64.b64decode(settings.APPLE_WALLET_P12_BASE64),
        settings.APPLE_WALLET_P12_PASSWORD.encode() or None,
    )
    apple = x509.load_der_x509_certificate((FILES / 'AppleWWDRCAG4.cer').read_bytes())
    return (
        pkcs7.PKCS7SignatureBuilder()
        .set_data(manifest)
        .add_signer(cert, key, hashes.SHA256())
        .add_certificate(apple)
        .sign(serialization.Encoding.DER, [pkcs7.PKCS7Options.DetachedSignature, pkcs7.PKCS7Options.Binary])
    )


def _b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def google_save_url(name, code, link=''):
    """A link that offers to save the card. Google makes the card from what is inside the link."""
    account = json.loads(base64.b64decode(settings.GOOGLE_WALLET_KEY_BASE64))
    issuer = settings.GOOGLE_WALLET_ISSUER_ID
    class_id = f'{issuer}.mhh-check-in'

    def text(value):
        return {'defaultValue': {'language': 'en-US', 'value': value}}

    claims = {
        'iss': account['client_email'],
        'aud': 'google',
        'typ': 'savetowallet',
        'iat': int(time.time()),
        'payload': {
            'genericClasses': [{'id': class_id}],
            'genericObjects': [{
                'id': f'{issuer}.{code}',
                'classId': class_id,
                'state': 'ACTIVE',
                'cardTitle': text(ORGANIZATION),
                'subheader': text('Participant name'),
                'header': text(name),
                'hexBackgroundColor': '#e69225',
                'barcode': {'type': 'CODE_128', 'value': code, 'alternateText': shown_code(code)},
                'logo': {'sourceUri': {'uri': f"{settings.PUBLIC_APP_BASE_URL.rstrip('/')}/mhh-wallet-logo.png"}},
                # Only one of these fits in a link this long, and the card already says Mission Hiring Hall.
                **({'linksModuleData': {'uris': [{'uri': link, 'description': 'My work profile'}]}} if link else {
                    'textModulesData': [
                        {'id': 'contact', 'header': ORGANIZATION, 'body': f'{ADDRESS}\n{WEBSITE} | {PHONE}'}]}),
            }],
        },
    }
    signed = '.'.join(
        _b64url(json.dumps(part, separators=(',', ':')).encode())
        for part in ({'alg': 'RS256', 'typ': 'JWT'}, claims)
    )
    key = serialization.load_pem_private_key(account['private_key'].encode(), password=None)
    signature = key.sign(signed.encode(), padding.PKCS1v15(), hashes.SHA256())
    url = f'https://pay.google.com/gp/v/save/{signed}.{_b64url(signature)}'
    # Too long, so keep the card working and leave the profile link off.
    return google_save_url(name, code) if link and len(url) > GOOGLE_LINK_LIMIT else url
