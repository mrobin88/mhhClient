"""
Clients reset their own MHH PIN with a code texted to the phone number on their record.

Staff still make the first PIN. The texted code is never saved in Messages, where staff could read it.
"""
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from careerclimb.models import ClimbAccount
from careerclimb.views import accounts_for_phone, new_pin_for
from clients.notifications import send_phone_text_message
from clients.phone_utils import normalize_login_phone

from .models import MAX_ATTEMPTS, PinReset

logger = logging.getLogger('clients')

CODE_TIME = timedelta(minutes=10)
# A text costs money and buzzes someone's phone, so nobody can ask for one over and over.
RESEND_TIME = timedelta(minutes=1)
MAX_CODES_A_DAY = 5


def texting_ready():
    return bool(settings.AZURE_COMMUNICATION_CONNECTION_STRING and settings.AZURE_COMMUNICATION_SMS_FROM)


def _new_code(account, taken):
    """Save a new code and return it, or '' if they have asked too often."""
    now = timezone.now()
    with transaction.atomic():
        ClimbAccount.objects.select_for_update().get(pk=account.pk)
        reset, _ = PinReset.objects.get_or_create(account=account)
        if now - reset.day_started > timedelta(days=1):
            reset.day_started, reset.codes_sent = now, 0
        if reset.codes_sent >= MAX_CODES_A_DAY or (reset.sent_at and now - reset.sent_at < RESEND_TIME):
            return ''
        code = f'{secrets.randbelow(1_000_000):06d}'
        while code in taken:
            code = f'{secrets.randbelow(1_000_000):06d}'
        reset.code_hash = make_password(code)
        reset.sent_at, reset.expires_at = now, now + CODE_TIME
        reset.codes_sent += 1
        reset.attempts = 0
        reset.save()
    return code


def send_codes(phone):
    """Runs in the background, so the answer is just as fast whether or not the number has a PIN."""
    taken = set()
    # Families share phones. Each person gets their own code, with their name on it.
    for account in accounts_for_phone(phone):
        if not account.client.sms:
            continue
        code = _new_code(account, taken)
        if not code:
            continue
        taken.add(code)
        name = (account.client.first_name or '').strip()
        sent, _ = send_phone_text_message(
            account.client.phone,
            f"{code} is the code to reset {name + chr(39) + 's' if name else 'your'} MHH PIN. It works for 10 minutes. "
            'MHH will never ask you for it. If you did not ask for this, ignore it.',
        )
        if not sent:
            logger.error('PIN reset text failed for client %s', account.client_id)


def use_code(phone, code):
    """Return (account, new PIN), or (None, '') when the code is wrong, used or too old."""
    accounts = {account.pk: account for account in accounts_for_phone(phone)}
    with transaction.atomic():
        resets = list(PinReset.objects.select_for_update().filter(
            account_id__in=accounts, expires_at__gt=timezone.now(), attempts__lt=MAX_ATTEMPTS,
        ).exclude(code_hash=''))
        if not resets:
            make_password(code)  # take as long as a real check
        match = next((reset for reset in resets if check_password(code, reset.code_hash)), None)
        if not match:
            for reset in resets:
                reset.attempts += 1
                reset.save(update_fields=['attempts'])
            return None, ''
        match.code_hash = ''
        match.save(update_fields=['code_hash'])
        account = accounts[match.account_id]
        return account, new_pin_for(account)


def is_phone(value):
    return len(normalize_login_phone(value)) >= 7
