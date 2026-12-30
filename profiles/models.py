"""Work profiles, certificates MHH has confirmed, employer accounts, job posts and who contacted whom."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

LISTING_TIME = timedelta(weeks=3)
MAX_ATTEMPTS = 5
LOCK_TIME = timedelta(minutes=15)
SESSION_TIME = timedelta(hours=12)


def new_slug():
    return secrets.token_urlsafe(9)


class WorkProfile(models.Model):
    """Exists only after the client makes one. Employers see it only while the listing is running."""

    DAYS = [
        ('mon', 'Monday'), ('tue', 'Tuesday'), ('wed', 'Wednesday'), ('thu', 'Thursday'),
        ('fri', 'Friday'), ('sat', 'Saturday'), ('sun', 'Sunday'),
    ]
    COLORS = [('orange', 'Orange'), ('blue', 'Blue'), ('green', 'Green'), ('plum', 'Plum'), ('slate', 'Slate')]
    FIELDS = [
        ('security', 'Security'),
        ('construction', 'Construction'),
        ('office', 'Office'),
        ('food', 'Food and hospitality'),
        ('cleaning', 'Cleaning and maintenance'),
        ('other', 'Other'),
    ]
    STATUSES = [('open', 'Open to work'), ('hired', 'Hired'), ('off', 'Not listed')]

    client = models.OneToOneField('clients.Client', on_delete=models.CASCADE, related_name='work_profile')
    slug = models.CharField(max_length=20, unique=True, default=new_slug, editable=False)
    headline = models.CharField(max_length=100)
    about = models.TextField(max_length=1500, blank=True)
    color = models.CharField(max_length=10, choices=COLORS, default='orange')
    # The shape of each of these is set in profile_forms.py.
    fields = models.JSONField(default=list, blank=True)
    hours = models.JSONField(default=dict, blank=True)
    hours_note = models.CharField(max_length=120, blank=True)
    experience = models.JSONField(default=list, blank=True)
    education = models.JSONField(default=list, blank=True)
    skills = models.JSONField(default=list, blank=True)
    languages = models.JSONField(default=list, blank=True)
    # A small square JPEG, so it can live here.
    photo = models.BinaryField(blank=True, default=bytes)
    photo_at = models.DateTimeField(null=True, blank=True)
    show_resume = models.BooleanField(default=False, help_text='Approved employers can open their resume.')
    status = models.CharField(max_length=10, choices=STATUSES, default='off')
    open_until = models.DateTimeField(null=True, blank=True)
    agreed_at = models.DateTimeField(help_text='When the client agreed to be shown to employers.')
    hired_at = models.DateTimeField(null=True, blank=True)
    proof_at = models.DateTimeField(null=True, blank=True, help_text='When proof of employment was uploaded.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Work profile {self.pk}'

    @classmethod
    def listed(cls):
        return cls.objects.filter(status='open', open_until__gt=timezone.now())

    @property
    def is_listed(self):
        return bool(self.status == 'open' and self.open_until and self.open_until > timezone.now())


class Credential(models.Model):
    """A certificate a staff member has checked. Only staff can add one, so employers can trust it."""

    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='credentials')
    name = models.CharField(max_length=100)
    issuer = models.CharField(max_length=100, blank=True)
    expires_on = models.DateField(null=True, blank=True)
    document = models.ForeignKey(
        'clients.Document', on_delete=models.SET_NULL, null=True, blank=True, related_name='credentials',
        help_text='The certificate itself. Only staff and the client can open it.')
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    verified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        constraints = [models.UniqueConstraint(fields=['client', 'name'], name='uniq_client_credential')]

    def __str__(self):
        return self.name

    @classmethod
    def current(cls):
        return cls.objects.filter(Q(expires_on=None) | Q(expires_on__gte=timezone.localdate()))


class Employer(models.Model):
    """
    Not a Django user on purpose, so an employer can never sign in to anything meant for staff.
    """

    STATUSES = [
        ('new', 'New'), ('payment', 'Waiting for payment'), ('active', 'Active'), ('declined', 'Declined'),
    ]

    company = models.CharField(max_length=120)
    contact_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    hiring_for = models.CharField(max_length=300)
    password_hash = models.CharField(max_length=128)
    login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default='new')
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.company

    @property
    def is_locked(self):
        return bool(self.locked_until and timezone.now() < self.locked_until)

    def set_password(self, password):
        self.password_hash = make_password(password)
        self.login_attempts = 0
        self.locked_until = None

    def check_password(self, password):
        return check_password(password, self.password_hash)

    def failed_login(self):
        Employer.objects.filter(pk=self.pk).update(login_attempts=F('login_attempts') + 1)
        Employer.objects.filter(pk=self.pk, login_attempts__gte=MAX_ATTEMPTS).update(
            login_attempts=0, locked_until=timezone.now() + LOCK_TIME)


class EmployerSession(models.Model):
    employer = models.ForeignKey(Employer, on_delete=models.CASCADE, related_name='sessions')
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField(db_index=True)

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode('utf-8')).hexdigest()

    @classmethod
    def start(cls, employer):
        cls.objects.filter(expires_at__lt=timezone.now()).delete()
        token = secrets.token_urlsafe(32)
        cls.objects.create(
            employer=employer, token_hash=cls.hash_token(token), expires_at=timezone.now() + SESSION_TIME)
        return token


class Job(models.Model):
    KINDS = [('full', 'Full time'), ('part', 'Part time'), ('temp', 'Temporary')]
    AREAS = [
        ('bayview', 'Bayview and Hunters Point'), ('chinatown', 'Chinatown and North Beach'),
        ('downtown', 'Downtown and Financial District'), ('excelsior', 'Excelsior and Outer Mission'),
        ('fillmore', 'Fillmore and Western Addition'), ('marina', 'Marina and Fisherman’s Wharf'),
        ('mission', 'Mission'), ('potrero', 'Potrero Hill and Dogpatch'), ('richmond', 'Richmond'),
        ('soma', 'SoMa and Mission Bay'), ('sunset', 'Sunset'), ('tenderloin', 'Tenderloin and Civic Center'),
        ('visitacion', 'Visitacion Valley'), ('sf', 'Other San Francisco'), ('eastbay', 'East Bay'),
        ('peninsula', 'Peninsula and SFO'), ('southbay', 'South Bay'), ('northbay', 'North Bay'),
        ('remote', 'Work from home'),
    ]

    employer = models.ForeignKey(Employer, on_delete=models.CASCADE, related_name='jobs')
    title = models.CharField(max_length=80)
    field = models.CharField(max_length=20, choices=WorkProfile.FIELDS)
    kind = models.CharField(max_length=10, choices=KINDS, default='full')
    pay_min = models.DecimalField(max_digits=9, decimal_places=2)
    pay_max = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    pay_per = models.CharField(max_length=5, choices=[('hour', 'Hour'), ('year', 'Year')], default='hour')
    area = models.CharField(max_length=20, choices=AREAS)
    address = models.CharField(max_length=120, blank=True)
    # The same shape as WorkProfile.hours, so the two can be compared.
    hours = models.JSONField(default=dict)
    credential = models.CharField(max_length=100, blank=True)
    details = models.TextField(max_length=1000, blank=True)
    is_open = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def hourly(self):
        """The most it pays by the hour, so yearly pay can be compared. 2,080 is a full-time year."""
        most = self.pay_max or self.pay_min
        return round(float(most) / (2080 if self.pay_per == 'year' else 1), 2)

    @property
    def pay(self):
        def dollars(amount):
            return f'${amount:,.2f}'.removesuffix('.00')
        top = f' to {dollars(self.pay_max)}' if self.pay_max else ''
        return f'{dollars(self.pay_min)}{top} {"an hour" if self.pay_per == "hour" else "a year"}'


class Contact(models.Model):
    """One application, or one message from an employer. This is what staff track."""

    SOURCES = [('applied', 'Applied'), ('employer', 'Employer reached out')]
    STATUSES = [
        ('new', 'New'), ('talking', 'Talking'), ('interview', 'Interview'),
        ('hired', 'Hired'), ('closed', 'Not a match'),
    ]

    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='employer_contacts')
    employer = models.ForeignKey(Employer, on_delete=models.CASCADE, related_name='contacts')
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True, related_name='contacts')
    source = models.CharField(max_length=10, choices=SOURCES)
    message = models.TextField(max_length=600, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default='new')
    shared = models.BooleanField(default=False, help_text='The client let this employer see their phone and email.')
    ended_by = models.CharField(max_length=10, blank=True, help_text='Who ended the conversation, if anyone.')
    client_seen = models.DateTimeField(default=timezone.now)
    employer_seen = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['client', 'job'], name='uniq_client_job_contact')]

    def __str__(self):
        return f'Contact {self.pk}'


class Message(models.Model):
    """Part of a conversation between a client and an employer. Staff can read these."""

    contact = models.ForeignKey(Contact, on_delete=models.CASCADE, related_name='messages')
    sender = models.CharField(max_length=10, choices=[('client', 'Client'), ('employer', 'Employer')])
    body = models.TextField(max_length=600)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']

    def __str__(self):
        return f'Message {self.pk}'


class EventRequest(models.Model):
    KINDS = [('spotlight', 'Spotlight event'), ('fair', 'Job fair')]
    STATUSES = [('new', 'New'), ('booked', 'Booked'), ('declined', 'Declined')]

    employer = models.ForeignKey(Employer, on_delete=models.CASCADE, related_name='events')
    kind = models.CharField(max_length=10, choices=KINDS)
    date = models.DateField()
    need = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=STATUSES, default='new')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_kind_display()} {self.date}'


class HireForm(models.Model):
    """
    The OEWD Employment and Education Verification Form for one hire.
    The employer fills it in and signs, then MHH signs. After that it cannot change.
    """

    TYPES = [('unsubsidized', 'Unsubsidized'), ('subsidized', 'Subsidized')]
    CATEGORIES = [
        ('regular', 'Regular employment'),
        ('apprenticeship', 'Registered apprenticeship or pre-apprenticeship'),
        ('internship', 'Internship'),
        ('work_based', 'Work-based learning'),
        ('other', 'Other'),
    ]

    contact = models.OneToOneField(Contact, on_delete=models.CASCADE, related_name='hire_form')
    address = models.CharField(max_length=100)
    city = models.CharField(max_length=50)
    state = models.CharField(max_length=2, default='CA')
    zip_code = models.CharField(max_length=10)
    job_title = models.CharField(max_length=80)
    start_date = models.DateField()
    duties = models.CharField(max_length=120)
    hourly_wage = models.DecimalField(max_digits=6, decimal_places=2)
    weekly_hours = models.DecimalField(max_digits=4, decimal_places=1)
    employment_type = models.CharField(max_length=15, choices=TYPES)
    category = models.CharField(max_length=15, choices=CATEGORIES)
    category_other = models.CharField(max_length=60, blank=True)
    benefits = models.BooleanField()
    unemployment_insurance = models.BooleanField()

    # An empty signature image means they chose to sign with their typed name.
    signer_name = models.CharField(max_length=50)
    signature = models.BinaryField(blank=True, default=bytes)
    signed_at = models.DateTimeField()
    provider_name = models.CharField(max_length=50, blank=True)
    provider_signature = models.BinaryField(blank=True, default=bytes)
    provider_signed_at = models.DateTimeField(null=True, blank=True)
    provider_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    placement = models.OneToOneField(
        'clients.JobPlacement', on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        help_text='The placement staff confirmed from this form.')

    class Meta:
        ordering = ['-signed_at']

    def __str__(self):
        return f'Hire form {self.pk}'


class PinReset(models.Model):
    """The latest code texted to a client who forgot their MHH PIN. Only the hash is kept."""
    account = models.OneToOneField('careerclimb.ClimbAccount', on_delete=models.CASCADE, related_name='pin_reset')
    code_hash = models.CharField(max_length=128, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    day_started = models.DateTimeField(default=timezone.now)
    codes_sent = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f'PIN reset {self.pk}'
