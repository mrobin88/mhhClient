"""After a scan, text the client to ask why they came in, put their answer on the visit note, and confirm it."""
import logging
import threading
from datetime import timedelta

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone

from clients.models import CaseNote, Client
from clients.models_extensions import ClientTextMessage
from clients.notifications import _send, _to_e164_us, record_client_email, send_text_message

logger = logging.getLogger('clients')

KEY_PREFIX = 'check-in:'
CONFIRM_KEY_PREFIX = 'check-in-confirm:'
JOBS_PAGE = 'https://missionhiringhall.org/jobseekers/'
REASON_LABEL = 'Why they came in (by text): '
# A text that arrives later than this is probably about something else.
REPLY_WINDOW = timedelta(hours=4)
# Words the phone carrier acts on. They are not a reason for a visit.
CARRIER_WORDS = {'stop', 'stopall', 'unsubscribe', 'cancel', 'end', 'quit', 'start', 'unstop', 'help', 'info'}


def reason_question(client):
    name = (client.first_name or '').strip() or 'there'
    return (
        f"Hi {name}, you're checked in at MHH. What are you here for? "
        'Reply with: class, resume help, job search, paperwork, or something else.'
    )


def confirmation(client):
    name = (client.first_name or '').strip()
    # The link is not last, so "Reply STOP" is never glued onto it.
    return (
        f"Thanks{', ' + name if name else ''}! You're in line, and staff will be with you soon.\n"
        f'While you wait, browse jobs and programs:\n{JOBS_PAGE}\nNo need to reply.'
    )


def will_ask(client):
    return bool(settings.SMS_CHECKIN_REASON_ENABLED and client.sms and _to_e164_us(client.phone))


def ask_reason(client_id, note_id):
    """Never raises: they are checked in whether or not the text goes out."""
    try:
        client = Client.objects.defer('ssn').get(pk=client_id)
        send_text_message(
            client=client,
            body=reason_question(client),
            dedupe_key=f'{KEY_PREFIX}{note_id}',
            require_enabled_flag=False,
        )
    except Exception:
        logger.exception('Check-in text failed for client %s', client_id)


def confirm_reply(client_id, note_id):
    """Never raises: their answer is saved whether or not this goes out."""
    try:
        client = Client.objects.defer('ssn').get(pk=client_id)
        if will_ask(client):
            send_text_message(
                client=client,
                body=confirmation(client),
                dedupe_key=f'{CONFIRM_KEY_PREFIX}{note_id}',
                require_enabled_flag=False,
            )
    except Exception:
        logger.exception('Check-in confirmation failed for client %s', client_id)


def run_in_background(job, *args):
    """The person at the door should not wait on the texting service."""
    def run():
        try:
            job(*args)
        finally:
            connections.close_all()

    threading.Thread(target=run, daemon=True).start()


def save_reply(message):
    """Add the first reply to the visit it answers, and confirm it. Every reply is still in Messages."""
    answer = (message.body or '').strip()
    phone = _to_e164_us(message.from_phone)
    if not answer or not phone or answer.lower().strip('.!') in CARRIER_WORDS:
        return
    # Matched by phone, not by client: families share phones, and this finds who was asked.
    question = ClientTextMessage.objects.filter(
        direction=ClientTextMessage.DIRECTION_OUTBOUND,
        status=ClientTextMessage.STATUS_SENT,
        to_phone=phone,
        dedupe_key__startswith=KEY_PREFIX,
        created_at__gte=timezone.now() - REPLY_WINDOW,
    ).order_by('-created_at').first()
    if not question:
        return
    with transaction.atomic():
        note = CaseNote.objects.select_for_update().filter(
            pk=question.dedupe_key.removeprefix(KEY_PREFIX), client_id=question.client_id,
        ).first()
        if note and REASON_LABEL not in note.content:
            note.content = f'{note.content}\n{REASON_LABEL}{answer[:1000]}'
            note.save(update_fields=['content', 'updated_at'])
            transaction.on_commit(
                lambda: run_in_background(confirm_reply, note.client_id, note.pk)
            )


def send_card_link(client, code, delivery):
    """Staff send a client the link to their own barcode. Returns (sent, message for staff)."""
    link = f"{settings.PUBLIC_APP_BASE_URL.rstrip('/')}/card/?c={code}"
    # The link goes first so "Reply STOP" is never glued onto it.
    body = f'{link}\nHi {client.first_name}, this is your MHH check-in card. Scan it at the front door.'
    if delivery == 'sms':
        if not _to_e164_us(client.phone):
            return False, 'This client does not have a phone number we can text.'
        log, _ = send_text_message(client, body, require_enabled_flag=False)
        if log.status == ClientTextMessage.STATUS_SENT:
            return True, f'Text sent to {client.phone}.'
        return False, 'The text could not be sent.'
    if not client.email:
        return False, 'This client does not have an email address.'
    subject = 'Your Mission Hiring Hall check-in card'
    sent = _send(subject, body, None, client.email)
    record_client_email(
        client, subject=subject, body=body, to_email=client.email, status='sent' if sent else 'failed',
    )
    return (True, f'Email sent to {client.email}.') if sent else (False, 'The email could not be sent.')
