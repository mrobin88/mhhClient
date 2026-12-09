"""
Email notification system for case notes, worker onboarding, and schedule updates
"""
import hashlib
import re

from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from datetime import date, timedelta
import logging

logger = logging.getLogger('clients')

WORKER_PORTAL_URL = 'https://blue-glacier-0c5f06410.3.azurestaticapps.net/worker.html'


def followup_stage(follow_up_date, today=None):
    """
    Return follow-up aging bucket for dashboards/scorecards.
    """
    if not follow_up_date:
        return 'no_followup'
    today = today or date.today()
    days_overdue = (today - follow_up_date).days
    if days_overdue <= 0:
        return 'current'
    if days_overdue >= 90:
        return 'overdue_90_plus'
    if days_overdue >= 60:
        return 'overdue_60_plus'
    if days_overdue >= 30:
        return 'overdue_30_plus'
    return 'overdue_under_30'


def _get_admin_base_url():
    return getattr(settings, 'ADMIN_BASE_URL', 'https://mhh-client-backend-cuambzgeg3dfbphd.centralus-01.azurewebsites.net')

def _get_from_email():
    return getattr(settings, 'DEFAULT_FROM_EMAIL', 'noreply@missionhiringhall.org')

def _send(subject, plain, html, recipient):
    """Send an email, return True on success."""
    try:
        send_mail(
            subject=subject,
            message=plain,
            from_email=_get_from_email(),
            recipient_list=[recipient],
            html_message=html,
            fail_silently=False,
        )
        logger.info('Email sent to %s: %s', recipient, subject)
        return True
    except Exception as e:
        logger.error('Email failed to %s: %s', recipient, e, exc_info=True)
        return False


def send_followup_alert(case_note, user_email):
    """Send email alert for a case note follow-up."""
    try:
        days_diff = (case_note.follow_up_date - date.today()).days
        status = "OVERDUE" if days_diff < 0 else f"Due in {days_diff} day{'s' if days_diff != 1 else ''}"
        admin_url = f"{_get_admin_base_url()}/admin/clients/casenote/{case_note.pk}/change/"

        context = {
            'case_note': case_note,
            'client': case_note.client,
            'status': status,
            'days_diff': days_diff,
            'is_overdue': days_diff < 0,
            'admin_url': admin_url,
            'follow_up_date': case_note.follow_up_date,
        }

        subject = f"Follow-up Alert: {case_note.client.full_name} - {status}"
        try:
            html = render_to_string('clients/emails/followup_alert.html', context)
            plain = render_to_string('clients/emails/followup_alert.txt', context)
        except Exception:
            html = None
            plain = (
                f"Case Note Follow-up Alert\n\n"
                f"Client: {case_note.client.full_name}\n"
                f"Follow-up Date: {case_note.follow_up_date}\n"
                f"Status: {status}\n\n"
                f"View in Admin: {admin_url}\n"
            )

        return _send(subject, plain, html, user_email)
    except Exception as e:
        logger.error('Failed to send follow-up alert: %s', e, exc_info=True)
        return False


def send_worker_welcome_email(worker_account):
    """
    Send welcome email when a worker account is approved.
    Returns True if sent, False if skipped or failed.
    """
    client = worker_account.client
    email = client.email
    if not email:
        logger.warning(
            'No email for worker %s (client %s) - skipping welcome email',
            worker_account.phone, client.full_name
        )
        return False

    context = {
        'worker_name': client.first_name or client.full_name,
        'full_name': client.full_name,
        'phone': worker_account.phone,
        'portal_url': WORKER_PORTAL_URL,
    }

    subject = f"Welcome to the Worker Portal - {client.first_name}"
    try:
        html = render_to_string('clients/emails/worker_welcome.html', context)
        plain = render_to_string('clients/emails/worker_welcome.txt', context)
    except Exception:
        html = None
        plain = (
            f"Hi {context['worker_name']},\n\n"
            f"Your worker portal account has been approved.\n\n"
            f"Log in here: {WORKER_PORTAL_URL}\n"
            f"Phone: {context['phone']}\n"
            f"PIN: Last 4 digits of your phone number\n\n"
            f"From there you clock in and out at your PitStop site with your phone location.\n\n"
            f"Questions? Talk to your supervisor.\n"
        )

    return _send(subject, plain, html, email)


def send_pitstop_application_alert(application):
    """
    Send alert email when a new Pit Stop application is submitted.
    Uses PITSTOP_APPLICATION_ALERT_EMAILS env (comma-separated).
    """
    recipients = getattr(settings, 'PITSTOP_APPLICATION_ALERT_EMAILS', '')
    if isinstance(recipients, str):
        recipients = [r.strip() for r in recipients.split(',') if r.strip()]
    if not recipients:
        logger.info('No PITSTOP_APPLICATION_ALERT_EMAILS configured; skipping alert for application %s', application.pk)
        return {'sent': 0, 'total': 0}

    client = application.client
    day_count = len(application.available_days_list)
    subject = f"New Pit Stop Application: {client.full_name}"
    plain = (
        f"New Pit Stop application submitted.\n\n"
        f"Client: {client.full_name}\n"
        f"Phone: {client.phone or '-'}\n"
        f"Email: {client.email or '-'}\n"
        f"Position: {application.position_applied_for}\n"
        f"Start Date: {application.available_start_date or '-'}\n"
        f"Employment Desired: {', '.join(application.employment_desired or []) or '-'}\n"
        f"Days Available: {day_count}\n"
        f"Submitted At: {application.created_at}\n\n"
        f"Review in admin:\n"
        f"{_get_admin_base_url()}/admin/clients/pitstopapplication/{application.pk}/change/\n"
    )

    sent = 0
    for recipient in recipients:
        if _send(subject, plain, None, recipient):
            sent += 1
    return {'sent': sent, 'total': len(recipients)}


def pitstop_application_received_body(client):
    first_name = (client.first_name or client.full_name or 'there').strip()
    return (
        f'Hi {first_name}, thank you for applying to the Mission Hiring Hall Pit Stop '
        'workforce program. We received your application and will review it within '
        '2 to 3 weeks. We will contact you if there are next steps. '
        'Pit Stop is a training program, not a job offer. Mission Hiring Hall.'
    )


def send_pitstop_application_received_sms(application):
    """
    Thank-you text to the applicant. Never raises — a failed text must not
    roll back the application they just submitted.
    """
    from .models_extensions import ClientTextMessage

    client = application.client
    if not getattr(settings, 'SMS_PITSTOP_APPLICATION_ENABLED', False):
        return 'disabled', 'Pit Stop application texts are turned off.'
    if not (client.phone or '').strip():
        return 'skipped', 'No phone number on file.'

    try:
        log, attempted = send_text_message(
            client=client,
            body=pitstop_application_received_body(client),
            purpose=ClientTextMessage.PURPOSE_PITSTOP_APPLICATION,
            dedupe_key=f'pitstop-application:{application.pk}',
            require_enabled_flag=False,
        )
    except Exception as exc:
        logger.error(
            'Pit Stop application SMS failed for application %s: %s',
            application.pk, exc, exc_info=True,
        )
        return 'failed', 'Text could not be sent.'

    if log.status == ClientTextMessage.STATUS_SENT:
        return 'sent', f'Text sent to {client.phone}.'
    if not attempted:
        return 'skipped', 'Text already sent for this application.'
    return 'failed', log.error_message or 'Text could not be sent.'


def _sms_client():
    connection_string = getattr(settings, 'AZURE_COMMUNICATION_CONNECTION_STRING', '')
    if not connection_string:
        raise RuntimeError('AZURE_COMMUNICATION_CONNECTION_STRING is not configured')
    try:
        from azure.communication.sms import SmsClient
    except ImportError as exc:
        raise RuntimeError('azure-communication-sms is not installed') from exc
    return SmsClient.from_connection_string(connection_string)


def _sms_from_number():
    from_number = getattr(settings, 'AZURE_COMMUNICATION_SMS_FROM', '')
    if not from_number:
        raise RuntimeError('AZURE_COMMUNICATION_SMS_FROM is not configured')
    return from_number


def _to_e164_us(phone):
    from .phone_utils import normalize_login_phone, phone_digits

    raw = str(phone or '').strip()
    raw = re.sub(r'(?i)\s*(?:ext\.?|x|#)\s*\d+\s*$', '', raw)
    digits = normalize_login_phone(raw)
    if len(digits) == 10:
        return f'+1{digits}'
    if len(digits) == 11 and digits.startswith('1'):
        return f'+{digits}'
    # Keep international-style +numbers if they are already entered that way.
    if raw.startswith('+'):
        raw_digits = phone_digits(raw)
        if len(raw_digits) >= 10:
            return f'+{raw_digits}'
    return ''


def _normalize_us_digits(phone):
    """Normalize to 11-digit US format (1XXXXXXXXXX) when possible."""
    from .phone_utils import normalize_login_phone

    digits = normalize_login_phone(phone or '')
    if len(digits) == 10:
        return f'1{digits}'
    if len(digits) == 11 and digits.startswith('1'):
        return digits
    return ''


def _compliance_footer():
    if not getattr(settings, 'SMS_APPEND_COMPLIANCE_FOOTER', True):
        return ''
    return getattr(settings, 'SMS_COMPLIANCE_FOOTER', ' Reply STOP to opt out.')


def _compose_sms_body(body):
    # Keep messages under segment-heavy lengths while preserving compliance footer.
    content = (body or '').strip()
    footer = _compliance_footer()
    if not footer:
        return content[:480]
    reserve = max(480 - len(footer), 0)
    return f'{content[:reserve].rstrip()}{footer}'


def _is_internal_phone_allowed(to_phone):
    """
    When internal-only mode is enabled, allow sends only to known app records.
    """
    if not getattr(settings, 'SMS_INTERNAL_ONLY', False):
        return True

    target_digits = _normalize_us_digits(to_phone)
    if not target_digits:
        return False

    from .models import Client
    from .models_extensions import WorkerAccount
    from users.models import StaffUser

    for raw_phone in Client.objects.exclude(phone__isnull=True).exclude(phone='').values_list('phone', flat=True):
        if _normalize_us_digits(raw_phone) == target_digits:
            return True
    for raw_phone in WorkerAccount.objects.exclude(phone='').values_list('phone', flat=True):
        if _normalize_us_digits(raw_phone) == target_digits:
            return True
    for raw_phone in StaffUser.objects.exclude(phone__isnull=True).exclude(phone='').values_list('phone', flat=True):
        if _normalize_us_digits(raw_phone) == target_digits:
            return True
    return False


def send_phone_text_message(phone, body, require_enabled_flag=False):
    """
    Send SMS to a raw phone number (not tied to a Client row).
    Returns (success: bool, detail: str).
    """
    to_phone = _to_e164_us(phone)
    if not to_phone:
        return False, 'Phone is not a valid SMS number'
    if not _is_internal_phone_allowed(to_phone):
        return False, 'Phone is not allowlisted for internal-only SMS mode'
    if require_enabled_flag and not getattr(settings, 'SMS_FOLLOWUP_ENABLED', False):
        return False, 'SMS_FOLLOWUP_ENABLED is false'

    try:
        result = _sms_client().send(
            from_=_sms_from_number(),
            to=[to_phone],
            message=_compose_sms_body(body),
            enable_delivery_report=True,
        )[0]
        if getattr(result, 'successful', False):
            message_id = getattr(result, 'message_id', '') or ''
            return True, f'{to_phone} ({message_id})' if message_id else to_phone
        err = getattr(result, 'error_message', '') or 'Azure SMS send failed'
        return False, err
    except Exception as exc:
        return False, str(exc)


def send_text_message(
    client,
    body,
    purpose='general',
    checkpoint_days=None,
    dedupe_key=None,
    require_enabled_flag=True,
):
    """
    Send and log one SMS via Azure Communication Services.
    If dedupe_key already exists as sent/pending, return that row instead of sending again.
    """
    from django.utils import timezone
    from .models_extensions import ClientTextMessage

    if dedupe_key:
        existing = ClientTextMessage.objects.filter(dedupe_key=dedupe_key).first()
        if existing and existing.status in {
            ClientTextMessage.STATUS_PENDING,
            ClientTextMessage.STATUS_SENT,
        }:
            return existing, False

    to_phone = _to_e164_us(client.phone)
    from_phone = getattr(settings, 'AZURE_COMMUNICATION_SMS_FROM', '')
    log_defaults = {
        'client': client,
        'direction': ClientTextMessage.DIRECTION_OUTBOUND,
        'purpose': purpose,
        'checkpoint_days': checkpoint_days,
        'to_phone': to_phone,
        'from_phone': from_phone,
        'body': body,
        'status': ClientTextMessage.STATUS_PENDING,
    }
    if dedupe_key:
        log, _ = ClientTextMessage.objects.get_or_create(
            dedupe_key=dedupe_key,
            defaults=log_defaults,
        )
    else:
        log = ClientTextMessage.objects.create(**log_defaults)

    if log.status == ClientTextMessage.STATUS_FAILED:
        log.to_phone = to_phone
        log.from_phone = from_phone
        log.body = body
        log.status = ClientTextMessage.STATUS_PENDING
        log.error_message = ''
        log.save(
            update_fields=[
                'to_phone',
                'from_phone',
                'body',
                'status',
                'error_message',
                'updated_at',
            ]
        )

    if not to_phone:
        log.status = ClientTextMessage.STATUS_FAILED
        log.error_message = 'Client phone is not a valid SMS number'
        log.save(update_fields=['status', 'error_message', 'updated_at'])
        return log, True

    if require_enabled_flag and not getattr(settings, 'SMS_FOLLOWUP_ENABLED', False):
        log.status = ClientTextMessage.STATUS_FAILED
        log.error_message = 'SMS_FOLLOWUP_ENABLED is false'
        log.save(update_fields=['status', 'error_message', 'updated_at'])
        return log, True

    try:
        result = _sms_client().send(
            from_=_sms_from_number(),
            to=[to_phone],
            message=_compose_sms_body(body),
            enable_delivery_report=True,
        )[0]
        log.provider_message_id = getattr(result, 'message_id', '') or ''
        log.provider_response = {
            'successful': getattr(result, 'successful', None),
            'http_status_code': getattr(result, 'http_status_code', None),
            'error_message': getattr(result, 'error_message', None),
        }
        if getattr(result, 'successful', False):
            log.status = ClientTextMessage.STATUS_SENT
            log.sent_at = timezone.now()
            log.error_message = ''
        else:
            log.status = ClientTextMessage.STATUS_FAILED
            log.error_message = getattr(result, 'error_message', '') or 'Azure SMS send failed'
    except Exception as exc:
        log.status = ClientTextMessage.STATUS_FAILED
        log.error_message = str(exc)

    log.save(
        update_fields=[
            'status',
            'provider_message_id',
            'provider_response',
            'error_message',
            'sent_at',
            'updated_at',
        ]
    )
    return log, True


def mission_hall_phone():
    """Public front-desk number clients can call about a class."""
    return (getattr(settings, 'MHH_PUBLIC_PHONE', '') or '(415) 626-1919').strip()


def _class_when(session):
    from django.utils import dateformat

    return (
        f'{dateformat.format(session.session_date, "l, F j")} at '
        f'{dateformat.time_format(session.start_time, "g:i A")}'
    )


def _class_first_name(client):
    return (client.first_name or client.full_name or 'there').strip()


def _class_location(session):
    return (session.location or getattr(session.template, 'location', '') or '').strip()


def class_confirmation_body(client, session):
    """
    Short notice that they are signed up. We do not ask them to text back.
    """
    parts = [
        f'Hi {_class_first_name(client)}, you are signed up for {session.template.name} on {_class_when(session)}.'
    ]
    location = _class_location(session)
    if location:
        parts.append(f'Where: {location}.')
    parts.append(f'Call {mission_hall_phone()} if you need to change this.')
    parts.append('Mission Hiring Hall.')
    return ' '.join(parts)


def class_updated_body(client, session):
    parts = [
        f'Hi {_class_first_name(client)}, your class {session.template.name} has changed.',
        f'It is now {_class_when(session)}.',
    ]
    location = _class_location(session)
    if location:
        parts.append(f'Where: {location}.')
    parts.append(f'Call {mission_hall_phone()} if you cannot come.')
    parts.append('Mission Hiring Hall.')
    return ' '.join(parts)


def class_cancelled_body(client, session):
    return (
        f'Hi {_class_first_name(client)}, {session.template.name} on {_class_when(session)} '
        f'has been cancelled. Call {mission_hall_phone()} if you have questions. Mission Hiring Hall.'
    )


def class_removed_body(client, session):
    return (
        f'Hi {_class_first_name(client)}, you are no longer signed up for '
        f'{session.template.name} on {_class_when(session)}. '
        f'We are working on a new schedule date. You can call us at {mission_hall_phone()} '
        f'or come in — or wait to hear from us. Mission Hiring Hall.'
    )


def process_inbound_sms(
    from_phone,
    body,
    to_phone='',
    provider_message_id='',
    provider_payload=None,
):
    """
    Log an inbound text so it shows in staff Messages.

    A reply does not change the class roster. We do not ask clients to text back.

    Returns a small dict for the webhook. Never raises.
    """
    from .models import Client
    from .models_extensions import ClientTextMessage
    from .phone_utils import find_all_by_normalized_phone, find_by_normalized_phone

    from_phone = (from_phone or '').strip()
    body = (body or '').strip()
    to_phone = (to_phone or '').strip()
    provider_message_id = (provider_message_id or '').strip()
    payload = provider_payload if isinstance(provider_payload, dict) else {}

    if provider_message_id:
        existing = ClientTextMessage.objects.filter(
            provider_message_id=provider_message_id,
            direction=ClientTextMessage.DIRECTION_INBOUND,
        ).first()
        if existing:
            return {'ok': True, 'duplicate': True, 'client_id': existing.client_id}

    matches = list(find_all_by_normalized_phone(Client.objects.all(), from_phone))
    if not matches:
        hit = find_by_normalized_phone(Client.objects.all(), from_phone)
        matches = [hit] if hit else []
    if not matches:
        logger.info('Inbound SMS from unknown number %s', from_phone)
        return {'ok': True, 'matched': False}

    client = matches[0]
    received_at = timezone.now()
    ClientTextMessage.objects.create(
        client=client,
        direction=ClientTextMessage.DIRECTION_INBOUND,
        purpose=ClientTextMessage.PURPOSE_GENERAL,
        to_phone=to_phone,
        from_phone=from_phone,
        body=body,
        status=ClientTextMessage.STATUS_RECEIVED,
        received_at=received_at,
        provider_message_id=provider_message_id,
        provider_response=payload,
    )
    try:
        from .text_campaigns import record_campaign_reply

        record_campaign_reply(matches, body, received_at, from_phone)
    except Exception:
        logger.exception('Could not attach inbound SMS to a text campaign')
    return {'ok': True, 'matched': True, 'client_id': client.pk, 'confirmed': False}


def class_confirmation_preview(client, session, today=None):
    """
    The message a client would get, and whether it will actually go out.

    Shared by the staff preview shown at sign-up time and by the real send, so
    the wording staff read on screen is the wording that gets texted.

    Returns (will_send, reason, body) where reason explains a 'no'.
    """
    body = class_confirmation_body(client, session)

    if not getattr(settings, 'SMS_CLASS_CONFIRMATION_ENABLED', False):
        return False, 'Class confirmation texts are turned off.', body
    if not (client.phone or '').strip():
        return False, 'No phone number on file.', body

    today = today or timezone.localdate()
    if session.status != 'scheduled' or session.session_date < today:
        return False, 'That class is not upcoming.', body

    return True, '', body


def send_class_confirmation(client, session, enrollment, today=None):
    """
    Text a client the date and time of the class they were just signed up for.

    Returns (outcome, detail) where outcome is 'sent', 'disabled', 'skipped', or
    'failed'. Never raises: adding someone to a roster must not depend on the SMS
    provider being reachable.
    """
    from .models_extensions import ClientTextMessage

    will_send, reason, body = class_confirmation_preview(client, session, today=today)
    if not will_send:
        if not getattr(settings, 'SMS_CLASS_CONFIRMATION_ENABLED', False):
            return 'disabled', reason
        return 'skipped', f'No text sent. {reason}'

    try:
        log, attempted = send_text_message(
            client=client,
            body=body,
            purpose=ClientTextMessage.PURPOSE_CLASS_CONFIRMATION,
            dedupe_key=f'class-confirmation:{enrollment.pk}',
            require_enabled_flag=False,
        )
    except Exception as exc:
        logger.error(
            'Class confirmation SMS failed for client %s session %s: %s',
            client.pk, session.pk, exc, exc_info=True,
        )
        return 'failed', 'Text could not be sent.'

    if log.status == ClientTextMessage.STATUS_SENT:
        return 'sent', f'Text sent to {client.phone}.'
    if not attempted:
        return 'skipped', 'Text already sent for this class.'
    return 'failed', log.error_message or 'Text could not be sent.'


def _class_texts_enabled():
    return bool(getattr(settings, 'SMS_CLASS_CONFIRMATION_ENABLED', False))


def send_class_roster_notice(enrollment, kind):
    """
    Text one enrolled client that a class changed, was cancelled, or they were removed.

    kind: 'updated' | 'cancelled' | 'removed'
    Never raises — roster edits must succeed even if SMS is down.
    """
    from .models_extensions import ClientTextMessage

    client = enrollment.client
    session = enrollment.session
    if kind == 'updated':
        body = class_updated_body(client, session)
        fingerprint = (
            f'{session.template.name}|{session.session_date}|{session.start_time}|'
            f'{session.end_time}|{_class_location(session)}'
        )
        dedupe_key = f'class-update:{session.pk}:{enrollment.pk}:{fingerprint}'
    elif kind == 'cancelled':
        body = class_cancelled_body(client, session)
        dedupe_key = f'class-cancelled:{session.pk}:{enrollment.pk}'
    else:
        body = class_removed_body(client, session)
        dedupe_key = None

    if not _class_texts_enabled():
        return 'disabled', 'Class confirmation texts are turned off.'
    if not (client.phone or '').strip():
        return 'skipped', 'No phone number on file.'

    try:
        log, attempted = send_text_message(
            client=client,
            body=body,
            purpose=ClientTextMessage.PURPOSE_CLASS_UPDATE,
            dedupe_key=dedupe_key,
            require_enabled_flag=False,
        )
    except Exception as exc:
        logger.error(
            'Class %s SMS failed for client %s session %s: %s',
            kind, client.pk, session.pk, exc, exc_info=True,
        )
        return 'failed', 'Text could not be sent.'

    if log.status == ClientTextMessage.STATUS_SENT:
        return 'sent', f'Text sent to {client.phone}.'
    if not attempted:
        return 'skipped', 'Text already sent for this change.'
    return 'failed', log.error_message or 'Text could not be sent.'


def record_client_email(
    client,
    *,
    subject,
    body,
    to_email,
    purpose='general',
    status='sent',
    error_message='',
    dedupe_key=None,
):
    """Store an email on the client profile. Does not send it."""
    from .models_extensions import ClientEmailMessage

    to_email = (to_email or '').strip()
    if not to_email:
        return None
    if dedupe_key:
        existing = ClientEmailMessage.objects.filter(dedupe_key=dedupe_key).first()
        if existing:
            return existing
    return ClientEmailMessage.objects.create(
        client=client,
        purpose=purpose,
        subject=subject[:200],
        body=body,
        to_email=to_email,
        status=status,
        error_message=(error_message or '')[:500],
        dedupe_key=dedupe_key or None,
        sent_at=timezone.now() if status == ClientEmailMessage.STATUS_SENT else None,
    )


def _class_email_dedupe(prefix, session, enrollment, fingerprint=''):
    digest = hashlib.sha256(fingerprint.encode()).hexdigest()[:16] if fingerprint else 'once'
    return f'{prefix}:{session.pk}:{enrollment.pk}:{digest}'[:120]


def send_class_roster_email(enrollment, kind):
    """
    Email one enrolled client that a class changed or was cancelled.

    kind: 'updated' | 'cancelled'
    Never raises.
    """
    from .models_extensions import ClientEmailMessage

    if kind not in ('updated', 'cancelled'):
        return 'skipped', ''

    client = enrollment.client
    session = enrollment.session
    to_email = (client.email or '').strip()
    if kind == 'updated':
        subject = f'{session.template.name} has changed'
        body = class_updated_body(client, session)
        fingerprint = (
            f'{session.template.name}|{session.session_date}|{session.start_time}|'
            f'{session.end_time}|{_class_location(session)}'
        )
        dedupe_key = _class_email_dedupe('class-update-email', session, enrollment, fingerprint)
    else:
        subject = f'{session.template.name} was cancelled'
        body = class_cancelled_body(client, session)
        dedupe_key = _class_email_dedupe('class-cancelled-email', session, enrollment)

    if not to_email:
        return 'skipped', 'No email on file.'
    if not _staff_email_can_send():
        return 'disabled', 'Email is not set up.'

    existing = ClientEmailMessage.objects.filter(
        dedupe_key=dedupe_key,
        status=ClientEmailMessage.STATUS_SENT,
    ).first()
    if existing:
        return 'skipped', 'Email already sent for this change.'

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
            fail_silently=False,
        )
    except Exception as exc:
        logger.error(
            'Class %s email failed for client %s session %s: %s',
            kind, client.pk, session.pk, exc, exc_info=True,
        )
        record_client_email(
            client,
            subject=subject,
            body=body,
            to_email=to_email,
            purpose=ClientEmailMessage.PURPOSE_CLASS_UPDATE,
            status=ClientEmailMessage.STATUS_FAILED,
            error_message=str(exc),
            dedupe_key=None,
        )
        return 'failed', 'Email could not be sent.'

    record_client_email(
        client,
        subject=subject,
        body=body,
        to_email=to_email,
        purpose=ClientEmailMessage.PURPOSE_CLASS_UPDATE,
        status=ClientEmailMessage.STATUS_SENT,
        dedupe_key=dedupe_key,
    )
    return 'sent', f'Email sent to {to_email}.'


def notify_active_roster(session, kind):
    """Text, and for a change or cancellation also email, everyone still on this session."""
    enrollments = list(
        session.enrollments.filter(status__in=['registered', 'attended']).select_related(
            'client', 'session', 'session__template'
        )
    )
    if not enrollments:
        return ''

    sent = 0
    failed = 0
    emailed = 0
    email_failed = 0
    for enrollment in enrollments:
        outcome, _detail = send_class_roster_notice(enrollment, kind)
        if outcome == 'sent':
            sent += 1
        elif outcome == 'failed':
            failed += 1
        if kind in ('updated', 'cancelled'):
            email_outcome, _email_detail = send_class_roster_email(enrollment, kind)
            if email_outcome == 'sent':
                emailed += 1
            elif email_outcome == 'failed':
                email_failed += 1

    parts = []
    if sent:
        parts.append(f'Texted {sent} client{"s" if sent != 1 else ""}.')
    if failed:
        parts.append(f'{failed} text{"s" if failed != 1 else ""} failed.')
    if emailed:
        parts.append(f'Emailed {emailed} client{"s" if emailed != 1 else ""}.')
    if email_failed:
        parts.append(f'{email_failed} email{"s" if email_failed != 1 else ""} failed.')
    return ' '.join(parts)


def notify_class_session_change(session, *, previous_status, details_changed):
    """Text and email everyone still on the roster after a session edit or cancel."""
    if session.status == 'cancelled' and previous_status != 'cancelled':
        kind = 'cancelled'
    elif details_changed and session.status == 'scheduled':
        kind = 'updated'
    else:
        return ''
    return notify_active_roster(session, kind)


def staff_review_sentence(result):
    sent = result.get('sent') or 0
    if sent == 1:
        return 'Emailed 1 staff member to check that the class information is correct.'
    if sent:
        return f'Emailed {sent} staff members to check that the class information is correct.'
    return ''


def combine_roster_notes(notes):
    sent = failed = emailed = email_failed = 0
    for note in notes:
        if not note:
            continue
        sent_match = re.search(r'Texted (\d+)', note)
        failed_match = re.search(r'(\d+) texts? failed', note)
        emailed_match = re.search(r'Emailed (\d+) client', note)
        email_failed_match = re.search(r'(\d+) emails? failed', note)
        if sent_match:
            sent += int(sent_match.group(1))
        if failed_match:
            failed += int(failed_match.group(1))
        if emailed_match:
            emailed += int(emailed_match.group(1))
        if email_failed_match:
            email_failed += int(email_failed_match.group(1))
    parts = []
    if sent:
        parts.append(f'Texted {sent} client{"s" if sent != 1 else ""}.')
    if failed:
        parts.append(f'{failed} text{"s" if failed != 1 else ""} failed.')
    if emailed:
        parts.append(f'Emailed {emailed} client{"s" if emailed != 1 else ""}.')
    if email_failed:
        parts.append(f'{email_failed} email{"s" if email_failed != 1 else ""} failed.')
    return ' '.join(parts)


def notify_session_saved(session, *, previous_status, previous_details, updated_by=''):
    """
    After a dated class is saved, text and email the roster when the date, time,
    place, or cancelled status changed, and ask staff to check the class list.
    """
    details_changed = previous_details != (
        session.session_date,
        session.start_time,
        session.end_time,
        (session.location or '').strip(),
    )
    cancelled = session.status == 'cancelled' and previous_status != 'cancelled'
    if details_changed and session.status == 'scheduled':
        session.enrollments.filter(
            status__in=['registered', 'attended'],
            confirmed_at__isnull=False,
        ).update(confirmed_at=None)
    try:
        roster_note = notify_class_session_change(
            session,
            previous_status=previous_status,
            details_changed=details_changed,
        )
    except Exception:
        logger.exception('Class change notices failed for session=%s', session.pk)
        roster_note = ''
    staff_note = ''
    if details_changed or cancelled:
        if cancelled:
            intro = (
                f'{session.template.name} on {session.session_date} was cancelled. '
                'Please make sure the class list is correct.'
            )
        else:
            intro = (
                f'{session.template.name} changed. Please make sure the date, time, '
                'and place are correct, and fix anything that is wrong.'
            )
        result = email_staff_class_review(
            lines=[class_review_line(session)],
            intro=intro,
            updated_by=updated_by,
        )
        staff_note = staff_review_sentence(result)
    return ' '.join(part for part in (roster_note, staff_note) if part)


def announce_template_change(template, previous, updated_by=''):
    """
    Copy a class's new time and place onto upcoming dates that still matched
    the old schedule, then text and email those rosters.

    previous keys: name, start_time, end_time, location, facilitator.
    Returns a note for the staff member who saved. Empty when nothing clients
    or staff need to hear about.
    """
    name_changed = previous['name'] != template.name
    schedule_changed = (
        previous['start_time'] != template.start_time
        or previous['end_time'] != template.end_time
        or previous['location'] != (template.location or '').strip()
    )
    facilitator_changed = previous['facilitator'] != (template.facilitator or '').strip()
    if not (name_changed or schedule_changed or facilitator_changed):
        return ''

    from .models_classes import ClassSession

    today = timezone.localdate()
    upcoming = list(
        ClassSession.objects.filter(template=template, status='scheduled', session_date__gte=today)
        .select_related('template')
        .order_by('session_date', 'start_time')
    )
    notes = []
    for session in upcoming:
        inherited_schedule = (
            session.start_time == previous['start_time']
            and session.end_time == previous['end_time']
            and (session.location or '').strip() == previous['location']
        )
        inherited_facilitator = (session.facilitator or '').strip() == previous['facilitator']
        update_fields = []
        if schedule_changed and inherited_schedule:
            session.start_time = template.start_time
            session.end_time = template.end_time
            session.location = template.location
            update_fields.extend(['start_time', 'end_time', 'location'])
        if facilitator_changed and inherited_facilitator:
            session.facilitator = template.facilitator
            update_fields.append('facilitator')
        if update_fields:
            session.save(update_fields=update_fields)
        client_facing = name_changed or (schedule_changed and inherited_schedule)
        if not client_facing:
            continue
        session.enrollments.filter(
            status__in=['registered', 'attended'],
            confirmed_at__isnull=False,
        ).update(confirmed_at=None)
        try:
            notes.append(notify_class_session_change(
                session,
                previous_status='scheduled',
                details_changed=True,
            ))
        except Exception:
            logger.exception('Class change notices failed for session=%s', session.pk)
    result = email_staff_class_review(
        lines=[class_review_line(session) for session in upcoming] or [
            f'{template.name} — {template.start_time} to {template.end_time}'
            + (f' — Where: {template.location}' if template.location else '')
        ],
        intro=(
            f'{template.name} was updated. Please check the date, time, place, '
            'and facilitator, and correct anything that is wrong.'
        ),
        updated_by=updated_by,
    )
    return ' '.join(
        part for part in (combine_roster_notes(notes), staff_review_sentence(result)) if part
    )


def _staff_email_can_send():
    backend = getattr(settings, 'EMAIL_BACKEND', '')
    if backend.endswith('locmem.EmailBackend') or backend.endswith('console.EmailBackend'):
        return True
    return bool((getattr(settings, 'EMAIL_HOST_PASSWORD', '') or '').strip())


def class_review_line(session):
    """One plain line of class facts for the staff review email."""
    from django.utils import dateformat

    when = (
        f'{dateformat.format(session.session_date, "l, F j")} at '
        f'{dateformat.time_format(session.start_time, "g:i A")}'
    )
    parts = [session.template.name, when]
    location = (session.location or '').strip()
    facilitator = (session.facilitator or '').strip()
    if location:
        parts.append(f'Where: {location}')
    if facilitator:
        parts.append(f'Facilitator: {facilitator}')
    return ' — '.join(parts)


def email_staff_class_review(*, lines, intro, updated_by=''):
    """
    Email active staff and ask them to correct the class information.

    Returns {'sent': int, 'reason': '' | 'unconfigured' | 'no_recipients' | 'failed'}.
    Never raises.
    """
    from django.contrib.auth import get_user_model

    if not _staff_email_can_send():
        return {'sent': 0, 'reason': 'unconfigured'}

    users = (
        get_user_model().objects.filter(is_active=True, is_staff=True)
        .exclude(email='')
        .exclude(email__isnull=True)
        .order_by('id')
    )
    seen = set()
    recipients = []
    for user in users:
        email = (user.email or '').strip()
        key = email.lower()
        if not key or key in seen:
            continue
        seen.add(key)
        recipients.append((user, email))
    if not recipients:
        return {'sent': 0, 'reason': 'no_recipients'}

    shown = list(lines[:40])
    extra = len(lines) - len(shown)
    if extra > 0:
        shown.append(f'And {extra} more dates. Open Classes for the full calendar.')
    if not shown:
        shown.append('No upcoming dates are on the calendar yet.')

    link = f"{getattr(settings, 'STAFF_APP_BASE_URL', '').rstrip('/')}/#/classes"
    sent = 0
    for user, email in recipients:
        name = (user.get_full_name() or '').strip() or user.username
        who = f'\n\nSaved by {updated_by}.' if updated_by else ''
        message = (
            f'Hi {name},\n\n'
            f'{intro}{who}\n\n'
            + '\n'.join(shown)
            + f'\n\nOpen Classes and correct anything that is wrong:\n{link}\n\n'
            'Mission Hiring Hall'
        )
        try:
            send_mail(
                subject='Please check the Mission Hiring Hall class information',
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            sent += 1
        except Exception:
            logger.exception('Class review email failed for %s', user.pk)
    if not sent:
        return {'sent': 0, 'reason': 'failed'}
    return {'sent': sent, 'reason': ''}


def progress_followup_body(client, checkpoint_days):
    first_name = (client.first_name or client.full_name or 'there').strip()
    return (
        f'Hi {first_name}, this is Mission Hiring Hall checking in {checkpoint_days} days after your intake. '
        'Please reply or call us to share your progress, make an appointment, or continue your work with us. '
        'Mission Hiring Hall'
    )


def _progress_anchor_date(client):
    start_field = getattr(settings, 'SMS_FOLLOWUP_START_FIELD', 'created_at')
    anchor = getattr(client, start_field, None) or client.created_at
    if hasattr(anchor, 'date'):
        return anchor.date()
    return anchor


def send_due_progress_followups(today=None, dry_run=False):
    """
    Send progress follow-up SMS at configured checkpoint days after client intake/start.
    Intended to run daily from Azure WebJob/Cron.
    """
    from datetime import date, timedelta
    from .models import Client
    from .models_extensions import ClientTextMessage

    today = today or date.today()
    checkpoints = getattr(settings, 'SMS_FOLLOWUP_CHECKPOINT_DAYS', [30, 60, 90, 120])
    window_days = max(int(getattr(settings, 'SMS_FOLLOWUP_WINDOW_DAYS', 1)), 1)
    start_field = getattr(settings, 'SMS_FOLLOWUP_START_FIELD', 'created_at')
    needed_fields = {'id', 'first_name', 'last_name', 'phone', 'created_at'}
    if start_field != 'created_at':
        needed_fields.add(start_field)
    clients = Client.objects.exclude(phone__isnull=True).exclude(phone='').only(*needed_fields)

    due = []
    for client in clients.iterator(chunk_size=500):
        anchor = _progress_anchor_date(client)
        if not anchor:
            continue
        age_days = (today - anchor).days
        for checkpoint in checkpoints:
            if checkpoint <= age_days < checkpoint + window_days:
                dedupe_key = f'client:{client.pk}:progress-followup:{checkpoint}'
                if ClientTextMessage.objects.filter(
                    dedupe_key=dedupe_key,
                    status__in=[
                        ClientTextMessage.STATUS_PENDING,
                        ClientTextMessage.STATUS_SENT,
                    ],
                ).exists():
                    continue
                due.append((client, checkpoint, dedupe_key))

    if dry_run:
        return {'due': due, 'sent': 0, 'failed': 0, 'skipped': 0, 'total_due': len(due)}

    if not getattr(settings, 'SMS_FOLLOWUP_ENABLED', False):
        return {'due': due, 'sent': 0, 'failed': 0, 'skipped': len(due), 'total_due': len(due)}

    sent = 0
    failed = 0
    skipped = 0
    for client, checkpoint, dedupe_key in due:
        log, attempted = send_text_message(
            client=client,
            body=progress_followup_body(client, checkpoint),
            purpose=ClientTextMessage.PURPOSE_PROGRESS_FOLLOWUP,
            checkpoint_days=checkpoint,
            dedupe_key=dedupe_key,
        )
        if not attempted:
            skipped += 1
        elif log.status == ClientTextMessage.STATUS_SENT:
            sent += 1
        else:
            failed += 1

    return {
        'due': due,
        'sent': sent,
        'failed': failed,
        'skipped': skipped,
        'total_due': len(due),
    }


def check_and_send_followup_alerts(days_before=1, send_to_staff=True):
    """
    Check for case notes with upcoming or overdue follow-ups and send alerts
    
    Args:
        days_before: Send alerts this many days before the follow-up date (default: 1)
        send_to_staff: If True, send to the staff_member email (default: True)
    
    Returns:
        dict with counts of emails sent
    """
    from .models import CaseNote
    from users.models import StaffUser
    
    today = date.today()
    alert_date = today + timedelta(days=days_before)
    
    # Find case notes with follow-ups due or overdue
    case_notes = CaseNote.objects.filter(
        follow_up_date__lte=alert_date
    ).exclude(
        follow_up_date__isnull=True
    ).select_related('client')
    
    sent_count = 0
    error_count = 0
    bucket_counts = {
        'current': 0,
        'overdue_under_30': 0,
        'overdue_30_plus': 0,
        'overdue_60_plus': 0,
        'overdue_90_plus': 0,
    }
    
    for note in case_notes:
        try:
            stage = followup_stage(note.follow_up_date, today=today)
            if stage in bucket_counts:
                bucket_counts[stage] += 1

            # Try to find user by staff_member name or email
            user_email = None
            
            if send_to_staff:
                # Try to match staff_member name to a user
                try:
                    # Try exact match first
                    user = StaffUser.objects.filter(
                        username__iexact=note.staff_member
                    ).first()
                    
                    if not user:
                        # Try matching by first/last name
                        name_parts = note.staff_member.split()
                        if len(name_parts) >= 2:
                            user = StaffUser.objects.filter(
                                first_name__iexact=name_parts[0],
                                last_name__iexact=name_parts[-1]
                            ).first()
                    
                    if user and user.email:
                        user_email = user.email
                except Exception as e:
                    logger.warning(f"Could not find user for staff_member '{note.staff_member}': {e}")
            
            # If no user email found, try to get from settings
            if not user_email:
                # Fallback: send to admin email or configured alert email
                user_email = getattr(settings, 'CASE_NOTE_ALERT_EMAIL', None)
                if not user_email:
                    # Try to get from first superuser
                    try:
                        admin_user = StaffUser.objects.filter(is_superuser=True).first()
                        if admin_user and admin_user.email:
                            user_email = admin_user.email
                    except:
                        pass
            
            if user_email:
                if send_followup_alert(note, user_email):
                    sent_count += 1
                else:
                    error_count += 1
            else:
                logger.warning(f"No email address found for case note {note.pk} follow-up alert")
                error_count += 1
                
        except Exception as e:
            logger.error(f"Error processing follow-up alert for case note {note.pk}: {e}", exc_info=True)
            error_count += 1
    
    return {
        'total_notes': case_notes.count(),
        'emails_sent': sent_count,
        'errors': error_count,
        'bucket_counts': bucket_counts,
    }

