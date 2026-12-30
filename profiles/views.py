"""Work profiles API. Three separate doors: clients (phone + PIN), employers (email + password), staff."""
import base64
import logging
import secrets
from functools import wraps
from pathlib import Path

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.text import slugify
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from barcodes.models import ClientBarcode
from barcodes.texts import run_in_background
from barcodes.views import card_data
from barcodes.visits import visit_summary
from barcodes.wallet import profile_link
from careerclimb.models import ClimbSession
from careerclimb.views import _session as client_session
from clients.document_upload_service import (
    IMAGE_OR_DOCUMENT_EXTENSIONS, save_client_document, validate_self_upload,
)
from clients.models import Client, Document, JobPlacement
from clients.staff_auth import StaffSessionAuthentication
from clients.staff_utils import staff_display_name, staff_skips_client_auto_assign as is_admin

from .hire_forms import FormError, read_form, read_signature, render
from .models import (
    LISTING_TIME, Contact, Credential, Employer, EmployerSession, EventRequest, HireForm, Job, Message,
    WorkProfile,
)
from . import alerts, pins
from .from_record import suggestions
from .profile_forms import read_job, read_photo, read_profile

logger = logging.getLogger('clients')

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
# After this many messages with no answer, wait for one. Keeps anyone from being flooded.
MAX_UNANSWERED = 5


class PublicThrottle(AnonRateThrottle):
    scope = 'profiles_public'
    rate = '60/min'


class SignedInThrottle(AnonRateThrottle):
    # Everyone at MHH shares one address, and an open conversation keeps checking for new messages.
    scope = 'profiles_signed_in'
    rate = '600/min'


class SignInThrottle(AnonRateThrottle):
    scope = 'profiles_sign_in'
    rate = '20/min'


class AccessRequestThrottle(AnonRateThrottle):
    scope = 'profiles_access_request'
    rate = '10/hour'


def error(detail, code=400):
    return Response({'detail': detail}, status=code)


def text(request, key, limit):
    value = request.data.get(key) if isinstance(request.data, dict) else None
    return value.strip()[:limit] if isinstance(value, str) else ''


# --- The three doors ---

def public(methods, *throttles):
    def wrap(view):
        view = throttle_classes(list(throttles) or [PublicThrottle])(view)
        return api_view(methods)(authentication_classes([])(permission_classes([AllowAny])(view)))
    return wrap


def for_client(methods):
    def wrap(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            session = client_session(request)
            if not session:
                return error('Please sign in again.', 401)
            client = Client.objects.defer('ssn').get(climb_account=session.account_id)
            return view(request, client, *args, **kwargs)
        return public(methods, SignedInThrottle)(inner)
    return wrap


def for_employer(methods):
    def wrap(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            token = (request.headers.get('Authorization') or '').removeprefix('Token ').strip()
            # Checked on every request, so turning an employer off works right away.
            employer = Employer.objects.filter(
                status='active',
                sessions__token_hash=EmployerSession.hash_token(token),
                sessions__expires_at__gt=timezone.now(),
            ).first() if token else None
            if not employer:
                return error('Please sign in again.', 401)
            return view(request, employer, *args, **kwargs)
        return public(methods, SignedInThrottle)(inner)
    return wrap


def for_staff(methods, admin=False):
    def wrap(view):
        @wraps(view)
        def inner(request, *args, **kwargs):
            if not request.user.is_staff:
                return error('Staff access required.', 403)
            if admin and not is_admin(request.user):
                return error('Only an admin can do this.', 403)
            return view(request, *args, **kwargs)
        return api_view(methods)(
            authentication_classes([StaffSessionAuthentication])(permission_classes([IsAuthenticated])(inner)))
    return wrap


# --- What each side is allowed to see ---

def short_name(client):
    return f'{client.first_name} {client.last_name[:1]}.'.strip()


def credential_data(row):
    return {'id': row.pk, 'name': row.name, 'issuer': row.issuer, 'expires_on': row.expires_on}


def person_data(profile, credentials):
    """The short version for search. No last name, phone, email, address or client number."""
    labels = dict(WorkProfile.FIELDS)
    return {
        'slug': profile.slug,
        'name': short_name(profile.client),
        'headline': profile.headline,
        'color': profile.color,
        'fields': [labels[key] for key in profile.fields if key in labels],
        'hours': profile.hours,
        'skills': profile.skills,
        'languages': profile.languages,
        'photo_version': int(profile.photo_at.timestamp()) if profile.photo_at else 0,
        'credentials': credentials,
        # The rest of the words on their page, so a search can find them.
        'more': ' '.join([
            profile.about, profile.hours_note,
            *(' '.join([row['title'], row['company'], row['details']]) for row in profile.experience),
            *(' '.join([row['school'], row['study']]) for row in profile.education),
        ]),
        'listed': profile.is_listed,
    }


def people_data(profiles):
    profiles = list(profiles)
    found = {}
    for row in Credential.current().filter(client__in=[p.client_id for p in profiles]):
        found.setdefault(row.client_id, []).append(credential_data(row))
    return [person_data(p, found.get(p.client_id, [])) for p in profiles]


def photo_url(profile):
    return 'data:image/jpeg;base64,' + base64.b64encode(bytes(profile.photo)).decode() if profile.photo else ''


def full_person_data(profile):
    """The whole profile page. Callers add the resume, which the public link never gets."""
    return {
        **people_data([profile])[0],
        'photo': photo_url(profile),
        'about': profile.about,
        'hours_note': profile.hours_note,
        'experience': profile.experience,
        'education': profile.education,
        'has_resume': False,
    }


def resume_file(client):
    """Their newest resume, whether they, staff or the signup form added it."""
    if client.resume:
        return client.resume
    document = client.documents.filter(doc_type='resume').first()
    return document.file if document and document.file else None


def resume_response(client):
    file = resume_file(client)
    return file_response(file, 'resume') if file else error('There is no resume yet.', 404)


def file_response(file, name):
    try:
        with file.open('rb') as handle:
            data = handle.read()
    except Exception:
        logger.exception('Could not open %s', file.name)
        return error('We could not open that file. Ask MHH staff for help.', 404)
    suffix = Path(file.name).suffix.lower()
    # Only say it is something a browser will open if the file really starts that way.
    kinds = [(b'%PDF', 'application/pdf'), (b'\xff\xd8\xff', 'image/jpeg'), (b'\x89PNG', 'image/png')]
    kind = next((kind for start, kind in kinds if data.startswith(start)), 'application/octet-stream')
    response = HttpResponse(data, content_type=kind)
    response['Content-Disposition'] = f'attachment; filename="{name}{suffix if suffix.isascii() else ""}"'
    response['Cache-Control'] = 'no-store'
    # Lets the page read the file name when the API is on another address.
    response['Access-Control-Expose-Headers'] = 'Content-Disposition'
    return response


def job_data(job):
    return {
        **{key: getattr(job, key) for key in (
            'id', 'title', 'field', 'kind', 'pay', 'hourly', 'area', 'address', 'hours', 'credential', 'details', 'is_open')},
        'field_label': job.get_field_display(), 'kind_label': job.get_kind_display(),
        'area_label': job.get_area_display(), 'company': job.employer.company,
    }


JOB_CHOICES = {'fields': WorkProfile.FIELDS, 'kinds': Job.KINDS, 'areas': Job.AREAS}


def contact_data(contact):
    return {
        'id': contact.pk,
        'source': contact.source,
        'source_label': contact.get_source_display(),
        'about': contact.job.title if contact.job else contact.message,
        'status': contact.status,
        'status_label': contact.get_status_display(),
        'shared': contact.shared,
        'ended_by': contact.ended_by,
        'unread': getattr(contact, 'unread', False),
        'created_at': contact.created_at,
    }


def with_unread(contacts, side):
    other = 'employer' if side == 'client' else 'client'
    return contacts.annotate(unread=Exists(
        Message.objects.filter(contact=OuterRef('pk'), sender=other, created_at__gt=OuterRef(f'{side}_seen'))))


# --- Conversations, the same for both sides ---

def conversation_data(contact):
    return {
        'ended_by': contact.ended_by,
        'messages': list(contact.messages.values('id', 'sender', 'body', 'created_at')),
    }


def add_message(contact, side, body):
    """Save a message, or return why not. Call with the contact locked."""
    if contact.ended_by:
        return 'This conversation has ended.'
    if contact.employer.status != 'active':
        return 'This employer is no longer on the site. Ask MHH staff if you need help.'
    last = list(contact.messages.order_by('-pk').values_list('sender', flat=True)[:MAX_UNANSWERED])
    if last == [side] * MAX_UNANSWERED:
        return 'Wait for them to answer before you send more. MHH can help you follow up.'
    Message.objects.create(contact=contact, sender=side, body=body)
    if contact.status == 'new' and contact.messages.values('sender').distinct().count() == 2:
        contact.status = 'talking'
        contact.save(update_fields=['status', 'updated_at'])
    return ''


def conversation(request, contacts, pk, side):
    """GET reads it and clears the 'new message' mark. POST { body } sends. POST { end: true } ends it."""
    if not contacts.filter(pk=pk).update(**{f'{side}_seen': timezone.now()}):
        return error('Conversation not found.', 404)
    if request.method == 'POST':
        with transaction.atomic():
            contact = contacts.select_for_update(of=('self',)).select_related('employer').get(pk=pk)
            if request.data.get('end') is True:
                if not contact.ended_by:
                    contact.ended_by = side
                    contact.save(update_fields=['ended_by', 'updated_at'])
            else:
                body = text(request, 'body', 600)
                problem = add_message(contact, side, body) if body else 'Write a message first.'
                if problem:
                    return error(problem)
    return Response(conversation_data(contacts.get(pk=pk)))


# --- Clients ---

def my_page(client):
    profile = WorkProfile.objects.filter(client=client).first()
    contacts = list(with_unread(client.employer_contacts.select_related('employer', 'job'), 'client'))
    applied = {c.job_id for c in contacts if c.job_id}
    keys = ('slug', 'headline', 'about', 'color', 'fields', 'hours', 'hours_note', 'experience', 'education',
            'skills', 'languages', 'show_resume', 'open_until', 'proof_at')
    file = resume_file(client)
    return Response({
        'first_name': client.first_name,
        'name': client.full_name,
        'public_name': short_name(client),
        'profile': profile and {
            **{key: getattr(profile, key) for key in keys},
            'photo': photo_url(profile),
            'status': 'open' if profile.is_listed else 'off' if profile.status == 'open' else profile.status,
        },
        'suggested': None if profile else suggestions(client),
        'has_resume': bool(file),
        'credentials': [
            # Only the client is told there is a file. Employers see the name, not the certificate.
            {**credential_data(row), 'has_file': bool(row.document_id)}
            for row in Credential.current().filter(client=client)],
        'jobs': [
            {**job_data(job), 'applied': job.pk in applied}
            for job in Job.objects.filter(is_open=True, employer__status='active').select_related('employer')[:200]
        ],
        'contacts': [{**contact_data(c), 'company': c.employer.company} for c in contacts],
        'fields': WorkProfile.FIELDS,
        'colors': WorkProfile.COLORS,
        'job_choices': JOB_CHOICES,
    })


@for_client(['GET', 'PUT'])
def me(request, client):
    if request.method == 'PUT':
        data = request.data if isinstance(request.data, dict) else {}
        try:
            values = read_profile(data)
            if not WorkProfile.objects.filter(client=client).update(**values, updated_at=timezone.now()):
                if data.get('agree') is not True:
                    return error('Check the box to agree before employers can see you.')
                # A new profile needs both of these. The rest can come later.
                values = {**read_profile({'headline': '', 'fields': [], **data})}
                now = timezone.now()
                WorkProfile.objects.get_or_create(client=client, defaults={
                    **values, 'agreed_at': now, 'status': 'open', 'open_until': now + LISTING_TIME})
        except FormError as problem:
            return error(str(problem))
    return my_page(client)


@for_client(['GET'])
def my_preview(request, client):
    """Exactly what an approved employer sees."""
    profile = WorkProfile.objects.filter(client=client).select_related('client').defer('client__ssn').first()
    if not profile:
        return error('Make your profile first.', 404)
    return Response({**full_person_data(profile), 'has_resume': profile.show_resume and bool(resume_file(client))})


@for_client(['POST', 'DELETE'])
def my_photo(request, client):
    photo, now = b'', None
    if request.method == 'POST':
        try:
            photo, now = read_photo(request.FILES.get('file')), timezone.now()
        except FormError as problem:
            return error(str(problem))
    if not WorkProfile.objects.filter(client=client).update(photo=photo, photo_at=now):
        return error('Make your profile first.')
    return my_page(client)


def bad_upload(upload):
    problem = validate_self_upload(upload)
    if problem:
        return problem
    suffix = Path(upload.name).suffix.lower()
    if suffix and suffix not in IMAGE_OR_DOCUMENT_EXTENSIONS:
        # The shared check trusts the type the browser claims. People open these, so check the name too.
        return 'Only images, PDF, Word, or text files are allowed.'
    return 'That file is too big. Use one under 15 MB.' if upload.size > MAX_UPLOAD_BYTES else ''


@for_client(['GET'])
def my_card(request, client):
    barcode, _ = ClientBarcode.objects.get_or_create(client=client)
    slug = WorkProfile.objects.filter(client=client).values_list('slug', flat=True).first()
    return Response({
        **card_data({'name': f'{client.first_name} {client.last_name}', 'code': barcode.code, 'link': profile_link(slug)}),
        # Pretend wallet buttons are for demos. Real clients only get buttons that work.
        'preview': settings.DEBUG,
        'visits': visit_summary(client.pk),
    })


@for_client(['GET'])
def my_credential_file(request, client, pk):
    row = client.credentials.select_related('document').filter(pk=pk).first()
    if not row or not row.document or not row.document.file:
        return error('There is no file for that certificate. Ask MHH staff to add it.', 404)
    return file_response(row.document.file, slugify(row.name) or 'certificate')


@for_client(['GET', 'POST'])
def my_resume(request, client):
    """GET downloads it. POST replaces it, here and on their MHH client record."""
    if request.method == 'GET':
        return resume_response(client)
    upload = request.FILES.get('file')
    problem = bad_upload(upload)
    if problem:
        return error(problem)
    save_client_document(client=client, doc_type='resume', upload=upload, uploaded_by='Client (work profile)')
    return my_page(client)


@for_client(['POST'])
def my_status(request, client):
    now, choice = timezone.now(), text(request, 'status', 10)
    # A form signed by the employer and MHH is the proof, so do not ask them for another.
    on_file = HireForm.objects.filter(
        contact__client=client, provider_signed_at__gt=now - LISTING_TIME).exists()
    values = {
        'open': {'status': 'open', 'open_until': now + LISTING_TIME, 'hired_at': None, 'proof_at': None},
        'hired': {'status': 'hired', 'hired_at': now, 'proof_at': now if on_file else None},
        'off': {'status': 'off'},
    }.get(choice)
    if not values:
        return error('Choose a status.')
    if not WorkProfile.objects.filter(client=client).update(**values, updated_at=now):
        return error('Make your profile first.')
    return my_page(client)


@for_client(['POST'])
def my_proof(request, client):
    profile = WorkProfile.objects.filter(client=client, status='hired').first()
    if not profile:
        return error('Tell us you were hired first.')
    upload = request.FILES.get('file')
    problem = bad_upload(upload)
    if problem:
        return error(problem)
    # Added, not replaced. The proof from an earlier job stays on file.
    save_client_document(
        client=client, doc_type='employment_proof', upload=upload, uploaded_by='Client (work profile)', replace=False)
    WorkProfile.objects.filter(pk=profile.pk).update(proof_at=timezone.now())
    return my_page(client)


@for_client(['POST'])
def apply(request, client):
    if not WorkProfile.objects.filter(client=client).exists():
        return error('Make your profile first. Employers get it when you apply.')
    job_id = request.data.get('job')
    job = Job.objects.filter(
        pk=job_id, is_open=True, employer__status='active').first() if isinstance(job_id, int) else None
    if not job:
        return error('That job is closed.', 404)
    Contact.objects.get_or_create(
        client=client, job=job, defaults={'employer': job.employer, 'source': 'applied', 'shared': True})
    return my_page(client)


@for_client(['POST'])
def share(request, client):
    contact_id = request.data.get('contact')
    if not isinstance(contact_id, int) or not client.employer_contacts.filter(pk=contact_id).update(shared=True):
        return error('We could not find that message.', 404)
    return my_page(client)


@for_client(['GET', 'POST'])
def my_conversation(request, client, pk):
    return conversation(request, client.employer_contacts, pk, 'client')


@public(['GET'])
def public_card(request, slug):
    profile = WorkProfile.listed().filter(slug=slug).select_related('client').defer('client__ssn').first()
    if not profile:
        return error('This profile is not open to work right now.', 404)
    return Response(full_person_data(profile))


@public(['GET'], SignedInThrottle)
def public_photo(request, slug):
    profile = WorkProfile.listed().filter(slug=slug).only('photo').first()
    if not profile or not profile.photo:
        return error('No photo.', 404)
    response = HttpResponse(bytes(profile.photo), content_type='image/jpeg')
    response['Cache-Control'] = 'private, max-age=300'
    return response


# --- Employers ---

@public(['POST'], SignInThrottle)
def send_pin_code(request):
    """Same answer for every number, so this cannot be used to look up who is a client."""
    phone = text(request, 'phone', 30)
    if not pins.is_phone(phone):
        return error('Enter your phone number.')
    if not pins.texting_ready():
        return error('We cannot send texts right now. Ask the front desk for a new PIN.', 503)
    run_in_background(pins.send_codes, phone)
    return Response({'detail': 'If that number has an MHH PIN, we texted it a code.'})


@public(['POST'], SignInThrottle)
def reset_pin(request):
    account, pin = pins.use_code(text(request, 'phone', 30), text(request, 'code', 10))
    if not account:
        return error('That code is wrong or too old. Try again, or get a new code.')
    return Response({'pin': pin, 'token': ClimbSession.start(account)})


@public(['POST'], AccessRequestThrottle)
def request_access(request):
    values = {
        'company': text(request, 'company', 120),
        'contact_name': text(request, 'contact_name', 100),
        'phone': text(request, 'phone', 20),
        'hiring_for': text(request, 'hiring_for', 300),
    }
    email = text(request, 'email', 254).lower()
    password = request.data.get('password')
    if not all(values.values()):
        return error('Fill in every box.')
    try:
        validate_email(email)
    except ValidationError:
        return error('Check the email address.')
    if not isinstance(password, str) or not 10 <= len(password) <= 128:
        return error('Use a password with at least 10 characters.')
    # Same answer when the email is already here, so this cannot be used to look up who has an account.
    employer, created = Employer.objects.get_or_create(
        email=email, defaults={**values, 'password_hash': make_password(password)})
    if created:
        alerts.access_requested(employer)
    return Response({'detail': 'Thank you. MHH will check your company and contact you.'}, status=201)


@public(['POST'], SignInThrottle)
def employer_login(request):
    password = request.data.get('password') if isinstance(request.data, dict) else None
    password = password if isinstance(password, str) else ''
    employer = Employer.objects.filter(email=text(request, 'email', 254).lower()).first()
    # The same answer when it is wrong, locked or was never made, so this cannot be used to look up who has an account.
    wrong = error(
        'That email and password do not match, or there were too many wrong tries. '
        'Check them, or wait 15 minutes and try again. Still stuck? Call MHH for a new password.')
    if not employer or employer.is_locked:
        make_password(password)  # take as long as a real check
        return wrong
    if not employer.check_password(password):
        employer.failed_login()
        return wrong
    Employer.objects.filter(pk=employer.pk).update(login_attempts=0, locked_until=None)
    if employer.status != 'active':
        return error({
            'new': 'MHH is still checking your company. We will contact you.',
            'payment': 'Your company is approved. MHH will contact you about the access fee. Questions? '
                       f'Email {settings.EMPLOYER_ALERT_EMAIL}.',
        }.get(employer.status, 'This account is not active. Contact MHH.'), 403)
    return Response({'token': EmployerSession.start(employer), 'company': employer.company})


@public(['POST'])
def employer_logout(request):
    token = (request.headers.get('Authorization') or '').removeprefix('Token ').strip()
    EmployerSession.objects.filter(token_hash=EmployerSession.hash_token(token)).delete()
    return Response({'ok': True})


@for_employer(['GET'])
def employer_home(request, employer):
    listed = WorkProfile.listed().select_related('client').defer('client__ssn', 'photo').order_by('-open_until')[:500]
    contacts = with_unread(
        employer.contacts.select_related('client', 'job', 'hire_form').defer('client__ssn'), 'employer')
    known = list(WorkProfile.objects.filter(client__employer_contacts__employer=employer)
                 .select_related('client').defer('client__ssn', 'photo').distinct())
    profiles = dict(zip([p.client_id for p in known], people_data(known)))
    last = HireForm.objects.filter(contact__employer=employer).first()
    return Response({
        'company': employer.company,
        'people': people_data(listed),
        'jobs': [job_data(job) for job in employer.jobs.select_related('employer')],
        'contacts': [{
            **contact_data(c),
            'name': c.client.full_name if c.shared else short_name(c.client),
            'phone': c.client.phone if c.shared else '',
            'email': (c.client.email or '') if c.shared else '',
            'profile': profiles.get(c.client_id) if c.shared or profiles.get(c.client_id, {}).get('listed') else None,
            'job': c.job_id,
            'hire_form': hire_form_data(c.hire_form) if hasattr(c, 'hire_form') else None,
        } for c in contacts],
        'last_address': last and {key: getattr(last, key) for key in ('address', 'city', 'state', 'zip_code')},
        'events': [event_data(event) for event in employer.events.all()],
        'fields': [label for _, label in WorkProfile.FIELDS],
        'job_choices': JOB_CHOICES,
        'credentials': sorted(set(Credential.current().values_list('name', flat=True))),
    })


def hire_form_data(form):
    keys = ('address', 'city', 'state', 'zip_code', 'job_title', 'start_date', 'duties', 'hourly_wage',
            'weekly_hours', 'employment_type', 'category', 'category_other', 'benefits', 'unemployment_insurance')
    return {
        **{key: getattr(form, key) for key in keys},
        'id': form.pk, 'signer_name': form.signer_name, 'signed_at': form.signed_at,
        'done': form.provider_signed_at is not None,
    }


def pdf_response(form):
    response = HttpResponse(render(form), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="employment-verification-{form.pk}.pdf"'
    response['Cache-Control'] = 'no-store'
    return response


def full_forms():
    return HireForm.objects.select_related('contact__client', 'contact__employer').defer('contact__client__ssn')


@for_employer(['POST'])
def save_hire_form(request, employer, pk):
    """The employer says they hired someone, fills in the OEWD form and signs. They can fix it until MHH signs."""
    try:
        values = read_form(request.data)
        name, signature = read_signature(request.data)
    except FormError as problem:
        return error(str(problem))
    with transaction.atomic():
        contact = employer.contacts.select_for_update().filter(pk=pk).first()
        if not contact:
            return error('Contact not found.', 404)
        if not contact.shared:
            return error('This person has not shared their details with you yet.')
        # Locked, so this waits if MHH is signing right now and then sees the signature.
        form = HireForm.objects.select_for_update().filter(contact=contact).first()
        if form and form.provider_signed_at:
            return error('MHH already signed this form. Call MHH if something is wrong.', 409)
        HireForm.objects.update_or_create(contact=contact, defaults={
            **values, 'signer_name': name, 'signature': signature, 'signed_at': timezone.now()})
        contact.status = 'hired'
        contact.save(update_fields=['status', 'updated_at'])
    return Response({'ok': True})


@for_employer(['GET'])
def employer_hire_pdf(request, employer, pk):
    form = full_forms().filter(pk=pk, contact__employer=employer).first()
    return pdf_response(form) if form else error('Form not found.', 404)


def event_data(event):
    return {
        'id': event.pk, 'kind': event.get_kind_display(), 'date': event.date, 'need': event.need,
        'status': event.status, 'status_label': event.get_status_display(),
    }


def find_person(employer, slug):
    """Listed people, plus anyone who applied to this employer or shared their details with them."""
    profile = WorkProfile.objects.filter(slug=slug).select_related('client').defer('client__ssn').first()
    if profile and (profile.is_listed or employer.contacts.filter(client_id=profile.client_id, shared=True).exists()):
        return profile
    return None


@for_employer(['GET'])
def person(request, employer, slug):
    profile = find_person(employer, slug)
    if not profile:
        return error('This person is not open to work right now.', 404)
    contacts = list(employer.contacts.filter(client_id=profile.client_id).select_related('job').order_by('ended_by', '-pk'))
    contact = contacts[0] if contacts else None
    shared = any(c.shared for c in contacts)
    return Response({
        **full_person_data(profile),
        **({'name': profile.client.full_name, 'phone': profile.client.phone, 'email': profile.client.email or '',
            'applied': [c.job.title for c in contacts if c.source == 'applied' and c.job]} if shared else {}),
        'has_resume': profile.show_resume and bool(resume_file(profile.client)),
        'contact': contact and contact.pk,
    })


@for_employer(['GET'])
def person_resume(request, employer, slug):
    profile = find_person(employer, slug)
    if not profile or not profile.show_resume:
        return error('This person is not sharing a resume.', 404)
    return resume_response(profile.client)


@for_employer(['POST'])
def reach_out(request, employer):
    message = text(request, 'message', 600)
    if not message:
        return error('Write a message first.')
    with transaction.atomic():
        # Locked so a double click cannot send twice.
        profile = WorkProfile.listed().select_for_update().filter(slug=text(request, 'slug', 20)).first()
        if not profile:
            return error('This person is no longer open to work.', 404)
        # One conversation per pair. Writing again adds to it, and an ended one stays ended.
        contact = employer.contacts.filter(client_id=profile.client_id, source='employer').first()
        if not contact:
            contact = Contact.objects.create(
                client_id=profile.client_id, employer=employer, source='employer', message=message)
        problem = add_message(contact, 'employer', message)
        if problem:
            return error(problem)
    return Response({'detail': 'Sent. Their answer shows up under Contacts.'}, status=201)


@for_employer(['GET', 'POST'])
def employer_conversation(request, employer, pk):
    return conversation(request, employer.contacts, pk, 'employer')


@for_employer(['POST'])
def post_job(request, employer):
    try:
        job = employer.jobs.create(**read_job(request.data if isinstance(request.data, dict) else {}))
    except FormError as problem:
        return error(str(problem))
    return Response(job_data(job), status=201)


@for_employer(['POST'])
def close_job(request, employer, pk):
    if not employer.jobs.filter(pk=pk).update(is_open=False):
        return error('Job not found.', 404)
    return Response({'ok': True})


@for_employer(['POST'])
def request_event(request, employer):
    kind, need = text(request, 'kind', 10), text(request, 'need', 200)
    try:
        date = parse_date(text(request, 'date', 10))
    except ValueError:
        date = None
    if kind not in dict(EventRequest.KINDS) or not need:
        return error('Choose an event and say who you need.')
    if not date or date <= timezone.localdate():
        return error('Choose a date after today.')
    event = employer.events.create(kind=kind, date=date, need=need)
    alerts.event_requested(event)
    return Response(event_data(event), status=201)


# --- Staff ---

def waiting_first(rows, done, limit):
    """Everything that still needs someone, however old, then only the newest finished ones."""
    return [*rows.filter(~done), *rows.filter(done)[:limit]]


@for_staff(['GET'])
def staff_tracking(request):
    contacts = Contact.objects.select_related('client', 'employer', 'job').defer('client__ssn')
    listed = waiting_first(contacts.annotate(message_count=Count('messages')), Q(status__in=('hired', 'closed')), 300)
    hired = WorkProfile.objects.filter(status='hired').select_related('client').defer('client__ssn')
    return Response({
        'can_approve': is_admin(request.user),
        'statuses': Contact.STATUSES,
        'counts': {
            'applied': contacts.filter(source='applied').count(),
            'employer': contacts.filter(source='employer').count(),
            'interview': contacts.filter(status='interview').count(),
            'hired': len(
                set(hired.values_list('client_id', flat=True))
                | set(contacts.filter(status='hired').values_list('client_id', flat=True))),
        },
        'contacts': [{
            **contact_data(c), 'client_id': c.client_id, 'name': c.client.full_name, 'company': c.employer.company,
            'message_count': c.message_count,
        } for c in listed],
        'hired': [{
            'client_id': p.client_id, 'name': p.client.full_name, 'hired_at': p.hired_at, 'proof_at': p.proof_at,
        } for p in waiting_first(hired.order_by('-hired_at'), Q(proof_at__isnull=False), 100)],
        'hire_forms': [{
            'id': f.pk, 'client_id': f.contact.client_id, 'name': f.contact.client.full_name,
            'company': f.contact.employer.company, 'job_title': f.job_title, 'signer_name': f.signer_name,
            # A string, because JSON would drop the microseconds and signing compares it exactly.
            'signed_at': f.signed_at.isoformat(), 'provider_name': f.provider_name, 'provider_signed_at': f.provider_signed_at,
            'start_date': f.start_date, 'hourly_wage': f.hourly_wage, 'weekly_hours': f.weekly_hours,
            'recorded': f.placement_id is not None,
        } for f in waiting_first(
            full_forms().defer('contact__client__ssn', 'signature', 'provider_signature'),
            Q(placement__isnull=False), 100)],
        'work_types': JobPlacement.WORK_TYPE_CHOICES,
        'my_name': staff_display_name(request.user),
        'employers': [{
            'id': e.pk, 'company': e.company, 'contact_name': e.contact_name, 'email': e.email, 'phone': e.phone,
            'hiring_for': e.hiring_for, 'status': e.status, 'status_label': e.get_status_display(),
        } for e in Employer.objects.exclude(status='declined')],
        'events': [
            {**event_data(event), 'company': event.employer.company}
            for event in EventRequest.objects.filter(status='new').select_related('employer')
        ],
    })


@for_staff(['POST'])
def staff_contact(request, pk):
    status = text(request, 'status', 10)
    if status not in dict(Contact.STATUSES):
        return error('Choose a status.')
    if not Contact.objects.filter(pk=pk).update(status=status, updated_at=timezone.now()):
        return error('Not found.', 404)
    return Response({'ok': True})


@for_staff(['GET'])
def staff_conversation(request, pk):
    contact = Contact.objects.filter(pk=pk).first()
    return Response(conversation_data(contact)) if contact else error('Conversation not found.', 404)


@for_staff(['POST'], admin=True)
def staff_employer(request, pk):
    """Approve, then mark paid. The page only offers the next step, and this checks it too."""
    employer = Employer.objects.filter(pk=pk).first()
    if not employer:
        return error('Employer not found.', 404)
    action = text(request, 'action', 20)
    if action == 'password':
        password = secrets.token_urlsafe(9)
        employer.set_password(password)
        employer.save(update_fields=['password_hash', 'login_attempts', 'locked_until'])
        employer.sessions.all().delete()
        return Response({'password': password})
    steps = {
        'approve': (['new', 'declined'], 'payment'),
        'paid': (['payment'], 'active'),
        'decline': (['new', 'payment', 'active'], 'declined'),
    }
    if action not in steps:
        return error('Choose what to do.')
    before, after = steps[action]
    if not Employer.objects.filter(pk=pk, status__in=before).update(status=after, reviewed_by=request.user):
        return error('Someone already changed this. Reload the page.', 409)
    if after == 'declined':
        employer.sessions.all().delete()
    elif after == 'payment':
        alerts.payment_due(employer)
    else:
        alerts.payment_received(employer)
    return Response({'ok': True})


@for_staff(['GET'])
def staff_hire_pdf(request, pk):
    form = full_forms().filter(pk=pk).first()
    return pdf_response(form) if form else error('Form not found.', 404)


@for_staff(['POST'])
def staff_sign_hire_form(request, pk):
    """MHH's signature. Finishes the form and files it in the client's Documents."""
    try:
        name, signature = read_signature(request.data)
    except FormError as problem:
        return error(str(problem))
    now = timezone.now()
    with transaction.atomic():
        if not HireForm.objects.select_for_update().filter(pk=pk).exists():
            return error('Form not found.', 404)
        form = full_forms().get(pk=pk)
        if form.provider_signed_at:
            return error('This form is already signed.', 409)
        # The employer can still make changes, so only sign the copy that was on the screen.
        if text(request, 'signed_at', 40) != form.signed_at.isoformat():
            return error('The employer just changed this form. Look at it again before you sign.', 409)
        form.provider_name, form.provider_signature = name, signature
        form.provider_signed_at, form.provider_user = now, request.user
        form.save(update_fields=['provider_name', 'provider_signature', 'provider_signed_at', 'provider_user'])
        client = form.contact.client
        # A new document every time. The upload helper would replace the form from an earlier job.
        Document.objects.create(
            client=client, doc_type='cb_emp_edu_verify', uploaded_by=staff_display_name(request.user)[:100],
            title=f'Employment verification, {form.contact.employer.company}'[:255],
            file=ContentFile(render(form), name=f'employment-verification-{client.pk}-{form.pk}.pdf'))
        WorkProfile.objects.filter(client=client, status='hired', proof_at=None).update(proof_at=now)
    return Response({'ok': True})


@for_staff(['POST'])
def staff_record_placement(request, pk):
    """Adds the hire to MHH's job placements, which the reports count. The facts come from the signed form."""
    work_type = text(request, 'work_type', 20)
    if work_type not in dict(JobPlacement.WORK_TYPE_CHOICES):
        return error('Choose full-time, part-time or contract.')
    with transaction.atomic():
        if not HireForm.objects.select_for_update().filter(pk=pk).exists():
            return error('Form not found.', 404)
        form = full_forms().get(pk=pk)
        if not form.provider_signed_at:
            return error('Sign the form for MHH first.', 409)
        if form.placement_id:
            return error('This placement is already in MHH’s records.', 409)
        form.placement = JobPlacement.objects.create(
            client=form.contact.client, employer=form.contact.employer.company, work_type=work_type,
            job_title=form.job_title, hourly_rate=form.hourly_wage, start_date=form.start_date,
            employer_address=f'{form.address}, {form.city}, {form.state} {form.zip_code}',
            notes='From the signed employment verification form.',
            created_by_user=request.user, created_by_name=staff_display_name(request.user)[:100])
        form.save(update_fields=['placement'])
    return Response({'ok': True})


@for_staff(['POST'], admin=True)
def staff_event(request, pk):
    status = text(request, 'status', 10)
    if status not in ('booked', 'declined'):
        return error('Choose a status.')
    if not EventRequest.objects.filter(pk=pk).update(status=status):
        return error('Not found.', 404)
    return Response({'ok': True})


def evidence(client):
    """What MHH already has on file that could back up a certificate. A person still has to look."""
    rows = [
        {'name': e.session.template.name, 'why': f'Attended class on {e.session.session_date:%b %-d, %Y}'}
        for e in client.class_enrollments.filter(status='attended').select_related('session__template')
        if e.session.template.category not in ('orientation', 'guard_orientation', 'resume_workshop')
    ]
    rows += [
        {'name': d.title[:100], 'why': f'Certificate uploaded on {d.created_at:%b %-d, %Y}', 'document': d.pk}
        for d in client.documents.filter(doc_type='certificate', credentials=None)
    ]
    if client.citybuild_stage == Client.CITYBUILD_STAGE_COMPLETED:
        rows.append({'name': 'City Build Academy', 'why': 'Marked completed in City Build'})
    return rows


def save_certificate(client, name, upload, staff):
    """Always a new document. The shared upload helper would replace their last certificate with this one."""
    suffix = Path(upload.name).suffix.lower() or '.jpg'
    upload.name = f'clients/{client.pk}/certificate/{secrets.token_hex(16)}{suffix}'
    return Document.objects.create(
        client=client, doc_type='certificate', title=name, file=upload, uploaded_by=staff[:100])


@for_staff(['GET', 'POST', 'DELETE'])
def staff_credentials(request, pk):
    client = Client.objects.defer('ssn').filter(pk=pk).first()
    if not client:
        return error('Client not found.', 404)
    if request.method == 'POST':
        name, expires = text(request, 'name', 100), text(request, 'expires_on', 10)
        if not name:
            return error('Add the name of the certificate.')
        try:
            expires_on = parse_date(expires) if expires else None
        except ValueError:
            expires_on = None
        if expires and not expires_on:
            return error('Check the expiration date.')
        values = {'issuer': text(request, 'issuer', 100), 'expires_on': expires_on, 'verified_by': request.user}
        upload, on_file = request.FILES.get('file'), text(request, 'document', 12)
        if upload:
            problem = bad_upload(upload)
            if problem:
                return error(problem)
        elif on_file:
            values['document'] = client.documents.filter(
                doc_type='certificate', pk=int(on_file) if on_file.isdecimal() else 0).first()
            if not values['document']:
                return error('That file is no longer there. Refresh the page and try again.')
        with transaction.atomic():
            if upload:
                values['document'] = save_certificate(client, name, upload, staff_display_name(request.user))
            # With no new file, the one already attached stays.
            Credential.objects.update_or_create(client=client, name=name, defaults=values)
    if request.method == 'DELETE':
        row = request.query_params.get('id', '')
        if not row.isdigit() or not client.credentials.filter(pk=row).delete()[0]:
            return error('Not found.', 404)
    confirmed = client.credentials.select_related('verified_by')
    names = {row.name.lower() for row in confirmed}
    profile = WorkProfile.objects.filter(client=client).first()
    return Response({
        'credentials': [{
            **credential_data(row),
            'has_file': bool(row.document_id),
            'verified_by': str(row.verified_by or ''),
            'verified_at': row.verified_at,
            'expired': bool(row.expires_on and row.expires_on < timezone.localdate()),
        } for row in confirmed],
        'evidence': [row for row in evidence(client) if row['name'].lower() not in names],
        'listed': bool(profile and profile.is_listed),
        'has_profile': profile is not None,
    })


def hire_step(form):
    if not form.provider_signed_at:
        return 'signed'
    return 'recorded' if form.placement_id else 'done'


@for_staff(['GET'])
def staff_client_hiring(request, pk):
    """Everything between this client and employers. Staff only: an employer never sees the others."""
    if not Client.objects.filter(pk=pk).exists():
        return error('Client not found.', 404)
    profile = WorkProfile.objects.filter(client_id=pk, status='hired').first()
    contacts = Contact.objects.filter(client_id=pk).select_related('employer', 'job', 'hire_form').annotate(
        message_count=Count('messages')).order_by('-created_at')
    return Response({
        'statuses': Contact.STATUSES,
        'hired_at': profile and profile.hired_at,
        'proof_at': profile and profile.proof_at,
        'contacts': [{
            **contact_data(c), 'company': c.employer.company, 'message_count': c.message_count,
            'hire_form': hire_step(c.hire_form) if hasattr(c, 'hire_form') else '',
        } for c in contacts],
    })
