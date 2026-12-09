"""Staff text-everyone campaigns.

The roster is the record of who was included. A reply only shows up when an
inbound text is matched to someone on that roster. Staff can still write a
note on each row, and uncheck SMS so the person is left out next time.
"""
from django.db.models import Count, Q
from django.utils import timezone

from .models import Client
from .models_extensions import ClientTextMessage, TextCampaign, TextCampaignRecipient
from .phone_utils import phone_digits

MAX_TITLE = 120
MAX_BODY = 450
MAX_NOTE = 280


class CampaignError(Exception):
    pass


class CampaignForbidden(CampaignError):
    pass


def user_can_approve_texts(user):
    """Administrators and superusers are the only people who can let a text go out."""
    if not user or not getattr(user, 'is_authenticated', False):
        return False
    if not getattr(user, 'is_staff', False):
        return False
    if getattr(user, 'is_superuser', False):
        return True
    return getattr(user, 'role', None) == 'admin'


def _iso(value):
    if not value:
        return ''
    return value.isoformat()


def _match_digits(value):
    digits = phone_digits(value or '')
    if len(digits) == 11 and digits.startswith('1'):
        return digits[1:]
    return digits


def format_phone(value):
    digits = _match_digits(value)
    if len(digits) == 10:
        return f'({digits[0:3]}) {digits[3:6]}-{digits[6:]}'
    return (value or '').strip()


def _as_text(value, label):
    if value is None:
        return ''
    if not isinstance(value, str):
        raise CampaignError(f'{label} has to be text.')
    return value.strip()


def _audience_rows():
    from .notifications import _to_e164_us

    sms_off = Client.objects.filter(sms=False).count()
    seen = {}
    rows = []
    no_usable = 0
    queryset = (
        Client.objects.filter(sms=True)
        .order_by('last_name', 'first_name', 'id')
    )
    for client in queryset.iterator():
        e164 = _to_e164_us(client.phone)
        if not e164:
            no_usable += 1
            continue
        skipped = e164 in seen
        if not skipped:
            seen[e164] = client.pk
        rows.append({'client': client, 'phone': e164, 'skipped': skipped})
    counts = {
        'will_text': len(seen),
        'same_phone': len(rows) - len(seen),
        'roster': len(rows),
        'no_usable_phone': no_usable,
        'sms_off': sms_off,
    }
    return rows, counts


def audience_summary():
    from .notifications import _compliance_footer

    _, counts = _audience_rows()
    counts['footer'] = (_compliance_footer() or '').strip()
    counts['body_limit'] = MAX_BODY
    return counts


def campaign_queryset():
    sent = TextCampaignRecipient.STATUS_SENT
    failed = TextCampaignRecipient.STATUS_FAILED
    skipped = TextCampaignRecipient.STATUS_SKIPPED
    pending = TextCampaignRecipient.STATUS_PENDING
    return TextCampaign.objects.annotate(
        recipient_count=Count('recipients'),
        sent_count=Count('recipients', filter=Q(recipients__status=sent)),
        failed_count=Count('recipients', filter=Q(recipients__status=failed)),
        skipped_count=Count('recipients', filter=Q(recipients__status=skipped)),
        pending_count=Count('recipients', filter=Q(recipients__status=pending)),
        reply_count=Count(
            'recipients',
            filter=Q(recipients__status=sent) & ~Q(recipients__reply_body=''),
        ),
        note_count=Count('recipients', filter=~Q(recipients__note='')),
    )


def get_campaign(pk):
    return campaign_queryset().filter(pk=pk).first()


def _rate(replies, sent):
    if not sent:
        return None
    return round((replies / sent) * 100)


def serialize_campaign(campaign):
    sent = campaign.sent_count
    replies = campaign.reply_count
    return {
        'id': campaign.pk,
        'title': campaign.title,
        'body': campaign.body,
        'status': campaign.status,
        'status_display': campaign.get_status_display(),
        'created_at': _iso(campaign.created_at),
        'finished_at': _iso(campaign.finished_at),
        'created_by_name': campaign.created_by_name,
        'approved_by_name': campaign.approved_by_name,
        'approved_at': _iso(campaign.approved_at),
        'declined_by_name': campaign.declined_by_name,
        'declined_at': _iso(campaign.declined_at),
        'recipient_count': campaign.recipient_count,
        'sent_count': sent,
        'failed_count': campaign.failed_count,
        'skipped_count': campaign.skipped_count,
        'pending_count': campaign.pending_count,
        'reply_count': replies,
        'note_count': campaign.note_count,
        'reply_rate': _rate(replies, sent),
    }


def _stage_label(client):
    if client.training_interest == 'pit_stop':
        return client.get_pit_stop_stage_display()
    if client.training_interest == 'citybuild':
        return client.get_citybuild_stage_display()
    return ''


def serialize_recipient(recipient):
    client = recipient.client
    return {
        'id': recipient.pk,
        'client_id': client.pk,
        'client_name': client.full_name,
        'phone': format_phone(recipient.phone or client.phone),
        'email': client.email or '',
        'program': client.get_training_interest_display(),
        'stage': _stage_label(client),
        'record_status': client.get_status_display(),
        'staff_name': client.staff_name or '',
        'status': recipient.status,
        'status_display': recipient.get_status_display(),
        'error_message': recipient.error_message,
        'sent_at': _iso(recipient.sent_at),
        'reply_body': recipient.reply_body,
        'replied_at': _iso(recipient.replied_at),
        'note': recipient.note,
        'sms': bool(client.sms),
    }


def serialize_campaign_detail(campaign):
    data = serialize_campaign(campaign)
    recipients = (
        campaign.recipients.select_related('client').order_by(
            'client__last_name', 'client__first_name', 'id'
        )
    )
    data['recipients'] = [serialize_recipient(row) for row in recipients]
    return data


def _send_one(campaign, recipient):
    from .notifications import send_text_message

    if recipient.text_message_id and recipient.status in {
        TextCampaignRecipient.STATUS_SENT,
        TextCampaignRecipient.STATUS_FAILED,
    }:
        return

    try:
        log, attempted = send_text_message(
            client=recipient.client,
            body=campaign.body,
            purpose=ClientTextMessage.PURPOSE_CAMPAIGN,
            dedupe_key=f'text-campaign:{campaign.pk}:{recipient.client_id}',
            require_enabled_flag=False,
        )
        if (
            not attempted
            and log.status == ClientTextMessage.STATUS_PENDING
            and not log.provider_message_id
        ):
            log.status = ClientTextMessage.STATUS_FAILED
            log.error_message = 'Send was interrupted before the carrier accepted it.'
            log.save(update_fields=['status', 'error_message', 'updated_at'])
            log, attempted = send_text_message(
                client=recipient.client,
                body=campaign.body,
                purpose=ClientTextMessage.PURPOSE_CAMPAIGN,
                dedupe_key=log.dedupe_key,
                require_enabled_flag=False,
            )
    except Exception as exc:
        recipient.status = TextCampaignRecipient.STATUS_FAILED
        recipient.error_message = str(exc)[:500]
        recipient.save(update_fields=['status', 'error_message'])
        return

    recipient.text_message = log
    recipient.phone = log.to_phone or recipient.phone
    if log.status == ClientTextMessage.STATUS_SENT:
        recipient.status = TextCampaignRecipient.STATUS_SENT
        recipient.sent_at = log.sent_at or timezone.now()
        recipient.error_message = ''
    else:
        recipient.status = TextCampaignRecipient.STATUS_FAILED
        recipient.error_message = log.error_message or 'Text could not be sent.'
    recipient.save(update_fields=[
        'text_message',
        'phone',
        'status',
        'sent_at',
        'error_message',
    ])


def deliver_pending(campaign):
    pending = (
        campaign.recipients.select_related('client')
        .filter(status=TextCampaignRecipient.STATUS_PENDING)
        .order_by('id')
    )
    for recipient in pending:
        _send_one(campaign, recipient)
    still_pending = campaign.recipients.filter(
        status=TextCampaignRecipient.STATUS_PENDING
    ).exists()
    campaign.status = (
        TextCampaign.STATUS_SENDING if still_pending else TextCampaign.STATUS_SENT
    )
    if not still_pending:
        campaign.finished_at = timezone.now()
    campaign.save(update_fields=['status', 'finished_at'])
    return campaign


def submit_campaign(title, body, user):
    """Save a text and its roster. It does not go out until an admin approves it."""
    from .staff_utils import staff_display_name

    title = _as_text(title, 'The name')
    body = _as_text(body, 'The text')
    if not title:
        raise CampaignError('Name this text so you can find it later.')
    if len(title) > MAX_TITLE:
        raise CampaignError('That name is too long.')
    if not body:
        raise CampaignError('Write the text first.')
    if len(body) > MAX_BODY:
        raise CampaignError(f'Keep the text under {MAX_BODY} characters.')

    rows, counts = _audience_rows()
    if counts['will_text'] < 1:
        raise CampaignError(
            'Nobody to text. People need a phone number and SMS checked.'
        )

    campaign = TextCampaign.objects.create(
        title=title,
        body=body,
        status=TextCampaign.STATUS_NEEDS_APPROVAL,
        created_by=user if getattr(user, 'is_authenticated', False) else None,
        created_by_name=staff_display_name(user) if user else '',
    )
    TextCampaignRecipient.objects.bulk_create([
        TextCampaignRecipient(
            campaign=campaign,
            client=row['client'],
            phone=row['phone'],
            status=(
                TextCampaignRecipient.STATUS_SKIPPED
                if row['skipped']
                else TextCampaignRecipient.STATUS_PENDING
            ),
            error_message=(
                'Same phone as another person on this text. Sent once.'
                if row['skipped']
                else ''
            ),
        )
        for row in rows
    ])
    return campaign


def approve_campaign(campaign, user):
    from .staff_utils import staff_display_name

    if not user_can_approve_texts(user):
        raise CampaignForbidden('Only an admin can approve a text.')
    if campaign.status == TextCampaign.STATUS_DECLINED:
        raise CampaignError('An admin already decided not to send this.')
    if campaign.status == TextCampaign.STATUS_NEEDS_APPROVAL:
        campaign.approved_by = user
        campaign.approved_by_name = staff_display_name(user)
        campaign.approved_at = timezone.now()
        campaign.status = TextCampaign.STATUS_SENDING
        campaign.save(update_fields=[
            'approved_by',
            'approved_by_name',
            'approved_at',
            'status',
        ])
    elif campaign.status not in {TextCampaign.STATUS_SENDING, TextCampaign.STATUS_SENT}:
        raise CampaignError('This text cannot be sent.')
    return deliver_pending(campaign)


def decline_campaign(campaign, user):
    from .staff_utils import staff_display_name

    if not user_can_approve_texts(user):
        raise CampaignForbidden('Only an admin can approve a text.')
    if campaign.status in {TextCampaign.STATUS_SENDING, TextCampaign.STATUS_SENT}:
        raise CampaignError('This text already went out.')
    if campaign.status == TextCampaign.STATUS_DECLINED:
        return campaign
    campaign.status = TextCampaign.STATUS_DECLINED
    campaign.declined_by_name = staff_display_name(user)
    campaign.declined_at = timezone.now()
    campaign.save(update_fields=['status', 'declined_by_name', 'declined_at'])
    return campaign


def update_recipient(recipient, note=None, sms=None):
    update_fields = []
    if note is not None:
        recipient.note = note.strip()[:MAX_NOTE]
        update_fields.append('note')
    if update_fields:
        recipient.save(update_fields=update_fields)
    if sms is not None:
        client = recipient.client
        client.sms = bool(sms)
        client.save(update_fields=['sms', 'updated_at'])
    return recipient


def record_campaign_reply(clients, body, received_at, from_phone):
    """Copy a matched inbound text onto the latest campaign for that phone."""
    if not (body or '').strip():
        return
    client_ids = [client.pk for client in clients if getattr(client, 'pk', None)]
    target = _match_digits(from_phone)
    if not client_ids and not target:
        return
    matched = Q(pk__in=[])
    if client_ids:
        matched |= Q(client_id__in=client_ids)
    if len(target) >= 10:
        matched |= Q(phone__endswith=target[-10:])
    recipient = (
        TextCampaignRecipient.objects.filter(
            matched,
            status__in=[
                TextCampaignRecipient.STATUS_SENT,
                TextCampaignRecipient.STATUS_SKIPPED,
            ],
        )
        .order_by('-campaign__created_at', '-id')
        .first()
    )
    if not recipient:
        return

    target = target or _match_digits(recipient.phone)
    if not target:
        return
    reply = body.strip()[:2000]
    rows = recipient.campaign.recipients.filter(
        status__in=[
            TextCampaignRecipient.STATUS_SENT,
            TextCampaignRecipient.STATUS_SKIPPED,
        ]
    )
    for row in rows:
        if _match_digits(row.phone) != target or row.reply_body:
            continue
        row.reply_body = reply
        row.replied_at = received_at
        row.save(update_fields=['reply_body', 'replied_at'])
