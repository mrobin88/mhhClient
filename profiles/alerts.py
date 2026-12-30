"""Emails that tell MHH an employer is waiting on them. They go to EMPLOYER_ALERT_EMAIL."""
import logging

from django.conf import settings
from django.core.mail import EmailMessage, get_connection

from clients.notifications import _staff_email_can_send

logger = logging.getLogger(__name__)


def tell_mhh(subject, employer, lines):
    """Replies go to the employer. A problem here never stops what the employer or staff member was doing."""
    if not settings.EMPLOYER_ALERT_EMAIL or not _staff_email_can_send():
        logger.info('Employer email not sent, because email is not set up: %s', subject)
        return False
    body = '\n'.join([
        *lines, '',
        f'Company: {employer.company}',
        f'Contact: {employer.contact_name}',
        f'Phone: {employer.phone}',
        f'Email: {employer.email}', '',
        'Open Jobs and employers in the staff app to follow up.',
    ])
    try:
        EmailMessage(
            subject=' '.join(f'{subject}: {employer.company}'.split()),
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[settings.EMPLOYER_ALERT_EMAIL],
            reply_to=[employer.email],
            connection=get_connection(timeout=10),
        ).send()
        return True
    except Exception:
        logger.exception('Could not email MHH about employer %s', employer.pk)
        return False


def access_requested(employer):
    tell_mhh('New employer request', employer, [
        'A company asked for access to client profiles. Check them, then approve or decline.',
        f'Hiring for: {employer.hiring_for}'])


def payment_due(employer):
    tell_mhh('Employer approved, payment needed', employer, [
        'This company is approved. Contact them about the access fee.',
        'Their access stays off until an admin marks the fee as paid.'])


def payment_received(employer):
    tell_mhh('Employer payment recorded', employer, ['An admin marked the access fee as paid. This company can sign in now.'])


def event_requested(event):
    tell_mhh(f'{event.get_kind_display()} request', event.employer, [
        f'Event: {event.get_kind_display()}',
        f'Date they want: {event.date:%A, %B} {event.date.day}, {event.date.year}',
        f'Who they need: {event.need}'])
