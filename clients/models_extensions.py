"""
Extended models for worker dispatch and availability tracking
"""
from django.conf import settings
from django.db import models
from django.utils import timezone
from datetime import timedelta
from .models import Client, CaseNote


class WorkSite(models.Model):
    """Pit Stop work sites where clients can be assigned"""
    
    SITE_TYPE_CHOICES = [
        ('pitstop', 'Pit Stop Location'),
        ('special_event', 'Special Event'),
        ('other', 'Other Site')
    ]
    
    name = models.CharField(max_length=200, help_text='Site name (e.g., "Mission & 16th Pit Stop")')
    site_type = models.CharField(max_length=20, choices=SITE_TYPE_CHOICES, default='pitstop')
    address = models.CharField(max_length=300)
    neighborhood = models.CharField(max_length=100, blank=True)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text='GPS latitude for clock-in/out geofence validation.',
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        help_text='GPS longitude for clock-in/out geofence validation.',
    )
    
    # Site details
    supervisor_name = models.CharField(max_length=100, blank=True)
    supervisor_phone = models.CharField(max_length=20, blank=True)
    supervisor_email = models.EmailField(blank=True)
    
    # Shift information
    typical_start_time = models.TimeField(help_text='Typical shift start time')
    typical_end_time = models.TimeField(blank=True, null=True, help_text='Typical shift end time (optional)')
    available_time_slots = models.JSONField(
        default=list,
        help_text='Available time slots: ["6-12", "13-21", "22-5"]'
    )
    max_workers_per_shift = models.IntegerField(default=2, help_text='Maximum workers per shift')
    
    # Status
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Work Site'
        verbose_name_plural = 'Work Sites'
    
    def __str__(self):
        return f"{self.name} ({self.neighborhood})" if self.neighborhood else self.name


def worker_punch_map_upload_to(instance, filename):
    """Store map snapshots under worker account id (no geofence validation)."""
    safe_name = (filename or 'map.png').split('/')[-1][:120]
    account_id = instance.worker_account_id or 'unknown'
    return f'worker_punches/{account_id}/{safe_name}'


def worker_max_shift_hours():
    try:
        return max(float(getattr(settings, 'WORKER_MAX_SHIFT_HOURS', 8.0)), 0)
    except (TypeError, ValueError):
        return 8.0


def worker_max_shift_delta():
    return timedelta(hours=worker_max_shift_hours())


def close_expired_open_punches(account=None, now=None):
    """Clock out open punches that have already passed the 8-hour cap."""
    now = now or timezone.now()
    cutoff = now - worker_max_shift_delta()
    punches = WorkerTimePunch.objects.filter(
        clock_out_at__isnull=True,
        clock_in_at__lt=cutoff,
    )
    if account is not None:
        punches = punches.filter(worker_account=account)
    closed = 0
    for punch in punches:
        if punch.close_if_past_max_shift(now=now):
            closed += 1
    return closed


class WorkerTimePunch(models.Model):
    """
    Worker clock in/out records with optional map snapshot for visual reference.
    """

    GEO_STATUS_CAPTURED = 'captured'
    GEO_STATUS_DENIED = 'denied'
    GEO_STATUS_UNAVAILABLE = 'unavailable'
    GEO_STATUS_TIMEOUT = 'timeout'
    GEO_STATUS_ERROR = 'error'
    GEO_STATUS_SKIPPED = 'skipped'

    GEO_STATUS_CHOICES = [
        (GEO_STATUS_CAPTURED, 'Location captured'),
        (GEO_STATUS_DENIED, 'Location permission denied'),
        (GEO_STATUS_UNAVAILABLE, 'Location unavailable'),
        (GEO_STATUS_TIMEOUT, 'Location lookup timed out'),
        (GEO_STATUS_ERROR, 'Location lookup failed'),
        (GEO_STATUS_SKIPPED, 'Location not attempted'),
    ]

    worker_account = models.ForeignKey(
        'WorkerAccount',
        on_delete=models.CASCADE,
        related_name='time_punches',
    )
    work_site = models.ForeignKey(
        WorkSite,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='time_punches',
        help_text='PitStop location selected for this clock in/out.',
    )
    clock_in_at = models.DateTimeField()
    clock_out_at = models.DateTimeField(null=True, blank=True)

    # Server-anchored times (authoritative for verification/audits).
    clock_in_server_received_at = models.DateTimeField(auto_now_add=True)
    clock_out_server_received_at = models.DateTimeField(null=True, blank=True)
    clock_in_client_reported_at = models.DateTimeField(null=True, blank=True)
    clock_out_client_reported_at = models.DateTimeField(null=True, blank=True)

    clock_in_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    clock_in_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    clock_in_accuracy_meters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    clock_in_geo_status = models.CharField(
        max_length=20,
        choices=GEO_STATUS_CHOICES,
        default=GEO_STATUS_SKIPPED,
    )
    clock_in_geo_error = models.CharField(max_length=200, blank=True)
    clock_in_geo_basic_ok = models.BooleanField(
        default=False,
        help_text='Basic validation check for clock-in location payload.',
    )
    clock_in_geo_basic_note = models.CharField(max_length=200, blank=True)

    clock_out_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    clock_out_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    clock_out_accuracy_meters = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    clock_out_geo_status = models.CharField(
        max_length=20,
        choices=GEO_STATUS_CHOICES,
        default=GEO_STATUS_SKIPPED,
    )
    clock_out_geo_error = models.CharField(max_length=200, blank=True)
    clock_out_geo_basic_ok = models.BooleanField(
        default=False,
        help_text='Basic validation check for clock-out location payload.',
    )
    clock_out_geo_basic_note = models.CharField(max_length=200, blank=True)

    clock_in_location_label = models.CharField(
        max_length=300,
        blank=True,
        help_text='Approximate address or cross streets at clock-in (display only).',
    )
    clock_out_location_label = models.CharField(
        max_length=300,
        blank=True,
        help_text='Approximate address or cross streets at clock-out (display only).',
    )
    clock_in_map_image = models.ImageField(
        upload_to=worker_punch_map_upload_to,
        null=True,
        blank=True,
        help_text='Static map snapshot at clock-in (visual reference only).',
    )
    clock_out_map_image = models.ImageField(
        upload_to=worker_punch_map_upload_to,
        null=True,
        blank=True,
        help_text='Static map snapshot at clock-out (visual reference only).',
    )

    # Unpaid meal break (single lunch per shift). Paid 10-minute rest breaks are
    # not tracked because they do not affect net paid hours. lat/long captured
    # for audit, mirroring the clock-in/out geolocation.
    lunch_start_at = models.DateTimeField(null=True, blank=True)
    lunch_end_at = models.DateTimeField(null=True, blank=True)
    lunch_start_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lunch_start_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lunch_end_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lunch_end_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ['-clock_in_at']
        verbose_name = 'Worker Time Punch'
        verbose_name_plural = 'Worker Time Punches'
        indexes = [
            models.Index(fields=['worker_account', 'clock_out_at']),
            models.Index(fields=['work_site', 'clock_out_at']),
            models.Index(fields=['clock_in_at']),
        ]

    def __str__(self):
        return f"{self.worker_account.client.full_name} clock-in {self.clock_in_at}"

    @property
    def is_on_lunch(self):
        return self.lunch_start_at is not None and self.lunch_end_at is None

    @property
    def lunch_minutes(self):
        """Completed lunch length in minutes, or 0 if no completed lunch."""
        if not self.lunch_start_at or not self.lunch_end_at:
            return 0
        seconds = max((self.lunch_end_at - self.lunch_start_at).total_seconds(), 0)
        return int(seconds // 60)

    def max_clock_out_at(self):
        if not self.clock_in_at:
            return None
        return self.clock_in_at + worker_max_shift_delta()

    def _finish_open_lunch(self, clock_out_at):
        if not self.lunch_start_at or self.lunch_end_at:
            return []
        fields = ['lunch_end_at']
        if self.lunch_start_at > clock_out_at:
            self.lunch_start_at = clock_out_at
            fields.append('lunch_start_at')
        self.lunch_end_at = clock_out_at
        return fields

    def apply_clock_out(self, proposed_out, *, received_at=None, silent=False):
        """Set clock-out, never later than 8 hours after clock-in. Returns save fields."""
        limit = self.max_clock_out_at()
        out = proposed_out
        if limit is not None and out > limit:
            out = limit
        received_at = received_at or proposed_out
        self.clock_out_at = out
        self.clock_out_server_received_at = received_at
        fields = ['clock_out_at', 'clock_out_server_received_at']
        fields.extend(self._finish_open_lunch(out))
        if silent:
            self.clock_out_geo_status = self.GEO_STATUS_SKIPPED
            self.clock_out_geo_basic_ok = False
            self.clock_out_geo_basic_note = ''
            fields.extend(
                ['clock_out_geo_status', 'clock_out_geo_basic_ok', 'clock_out_geo_basic_note']
            )
        return fields

    def close_if_past_max_shift(self, now=None):
        """If still open past 8 hours, clock out at the 8-hour mark. Saves the row."""
        if self.clock_out_at or not self.clock_in_at:
            return False
        now = now or timezone.now()
        limit = self.max_clock_out_at()
        if not limit or now <= limit:
            return False
        fields = self.apply_clock_out(limit, received_at=now, silent=True)
        self.save(update_fields=fields)
        return True

    @property
    def net_hours(self):
        """Paid hours = worked time minus the unpaid lunch. None if still open. Never over 8."""
        if not self.clock_in_at or not self.clock_out_at:
            return None
        worked = max((self.clock_out_at - self.clock_in_at).total_seconds(), 0)
        net_seconds = max(worked - self.lunch_minutes * 60, 0)
        hours = round(net_seconds / 3600, 2)
        return min(hours, worker_max_shift_hours())


class ClientTextMessage(models.Model):
    """SMS log for client/worker outreach sent through Azure Communication Services."""

    DIRECTION_OUTBOUND = 'outbound'
    DIRECTION_INBOUND = 'inbound'

    STATUS_PENDING = 'pending'
    STATUS_SENT = 'sent'
    STATUS_FAILED = 'failed'
    STATUS_RECEIVED = 'received'

    PURPOSE_PROGRESS_FOLLOWUP = 'progress_followup'
    PURPOSE_CLASS_CONFIRMATION = 'class_confirmation'
    PURPOSE_CLASS_UPDATE = 'class_update'
    PURPOSE_ASSIGNMENT = 'assignment'
    PURPOSE_PITSTOP_APPLICATION = 'pitstop_application'
    PURPOSE_CAMPAIGN = 'campaign'
    PURPOSE_GENERAL = 'general'

    DIRECTION_CHOICES = [
        (DIRECTION_OUTBOUND, 'Outbound'),
        (DIRECTION_INBOUND, 'Inbound'),
    ]
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_SENT, 'Sent'),
        (STATUS_FAILED, 'Failed'),
        (STATUS_RECEIVED, 'Received'),
    ]
    PURPOSE_CHOICES = [
        (PURPOSE_PROGRESS_FOLLOWUP, 'Progress follow-up'),
        (PURPOSE_CLASS_CONFIRMATION, 'Class confirmation'),
        (PURPOSE_CLASS_UPDATE, 'Class update'),
        (PURPOSE_ASSIGNMENT, 'Assignment'),
        (PURPOSE_PITSTOP_APPLICATION, 'Pit Stop application'),
        (PURPOSE_CAMPAIGN, 'Text everyone'),
        (PURPOSE_GENERAL, 'General'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='text_messages')
    direction = models.CharField(max_length=20, choices=DIRECTION_CHOICES, default=DIRECTION_OUTBOUND)
    purpose = models.CharField(max_length=30, choices=PURPOSE_CHOICES, default=PURPOSE_GENERAL)
    checkpoint_days = models.PositiveIntegerField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    to_phone = models.CharField(max_length=20, blank=True)
    from_phone = models.CharField(max_length=20, blank=True)
    body = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    provider_message_id = models.CharField(max_length=120, blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Client Text Message'
        verbose_name_plural = 'Client Text Messages'
        indexes = [
            models.Index(fields=['client', 'purpose', 'checkpoint_days']),
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['direction', 'created_at']),
        ]

    def __str__(self):
        return f"{self.client.full_name} {self.purpose} SMS {self.status}"


class ClientEmailMessage(models.Model):
    """Email the system sent to a client. Shown on the client profile with their texts."""

    STATUS_SENT = 'sent'
    STATUS_FAILED = 'failed'

    PURPOSE_CLASS_CONFIRMATION = 'class_confirmation'
    PURPOSE_CLASS_UPDATE = 'class_update'
    PURPOSE_GENERAL = 'general'

    STATUS_CHOICES = [
        (STATUS_SENT, 'Sent'),
        (STATUS_FAILED, 'Failed'),
    ]
    PURPOSE_CHOICES = [
        (PURPOSE_CLASS_CONFIRMATION, 'Class confirmation'),
        (PURPOSE_CLASS_UPDATE, 'Class update'),
        (PURPOSE_GENERAL, 'General'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='email_messages')
    purpose = models.CharField(max_length=30, choices=PURPOSE_CHOICES, default=PURPOSE_GENERAL)
    subject = models.CharField(max_length=200)
    body = models.TextField()
    to_email = models.CharField(max_length=254)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_SENT)
    error_message = models.TextField(blank=True)
    dedupe_key = models.CharField(max_length=120, unique=True, null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Client Email'
        verbose_name_plural = 'Client Emails'
        indexes = [
            models.Index(fields=['client', 'created_at']),
        ]

    def __str__(self):
        return f"{self.client.full_name} email {self.status}"


class TextCampaign(models.Model):
    """One text written by staff and sent to everyone with SMS checked."""

    STATUS_NEEDS_APPROVAL = 'needs_approval'
    STATUS_DECLINED = 'declined'
    STATUS_SENDING = 'sending'
    STATUS_SENT = 'sent'
    STATUS_CHOICES = [
        (STATUS_NEEDS_APPROVAL, 'Waiting for an admin'),
        (STATUS_DECLINED, 'Not sent'),
        (STATUS_SENDING, 'Sending'),
        (STATUS_SENT, 'Sent'),
    ]

    title = models.CharField(max_length=120)
    body = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_NEEDS_APPROVAL,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='text_campaigns',
    )
    created_by_name = models.CharField(max_length=100, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='approved_text_campaigns',
    )
    approved_by_name = models.CharField(max_length=100, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    declined_by_name = models.CharField(max_length=100, blank=True)
    declined_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Text campaign'
        verbose_name_plural = 'Text campaigns'

    def __str__(self):
        return self.title


class TextCampaignRecipient(models.Model):
    """One person on a text-everyone roster, whether the text went out or not."""

    STATUS_PENDING = 'pending'
    STATUS_SENT = 'sent'
    STATUS_FAILED = 'failed'
    STATUS_SKIPPED = 'skipped'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Waiting to send'),
        (STATUS_SENT, 'Sent'),
        (STATUS_FAILED, 'Failed'),
        (STATUS_SKIPPED, 'Same phone'),
    ]

    campaign = models.ForeignKey(
        TextCampaign,
        on_delete=models.CASCADE,
        related_name='recipients',
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='text_campaign_recipients',
    )
    phone = models.CharField(max_length=20, blank=True)
    text_message = models.ForeignKey(
        ClientTextMessage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='campaign_recipients',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    reply_body = models.TextField(blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=280, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['client__last_name', 'client__first_name', 'id']
        verbose_name = 'Text campaign recipient'
        verbose_name_plural = 'Text campaign recipients'
        constraints = [
            models.UniqueConstraint(
                fields=['campaign', 'client'],
                name='uniq_text_campaign_client',
            ),
        ]
        indexes = [
            models.Index(fields=['campaign', 'status'], name='clients_txt_camp_status_idx'),
        ]

    def __str__(self):
        return f'{self.campaign_id} {self.client_id} {self.status}'


class WorkerAccount(models.Model):
    """Authentication account for PitStop workers to access worker portal"""

    STATUS_APPLICANT = 'applicant'
    STATUS_ACTIVE = 'active'
    STATUS_INACTIVE = 'inactive'

    STATUS_CHOICES = [
        (STATUS_APPLICANT, 'Applicant'),
        (STATUS_ACTIVE, 'Active Worker'),
        (STATUS_INACTIVE, 'Inactive'),
    ]
    
    client = models.OneToOneField(
        Client, 
        on_delete=models.CASCADE, 
        related_name='worker_account',
        help_text='Link to client record'
    )
    phone = models.CharField(
        max_length=20, 
        unique=True,
        help_text='Phone number for login (must match client phone)'
    )
    pin_hash = models.CharField(
        max_length=128,
        help_text='Hashed 4-6 digit PIN for authentication'
    )
    
    # Account status (single gate: is_active = can use portal; is_approved is kept in sync for legacy/admin)
    is_active = models.BooleanField(
        default=True,
        verbose_name='Portal access',
        help_text='When on, this worker can log in to the PitStop worker portal.',
    )
    is_approved = models.BooleanField(
        default=True,
        help_text='Synced with portal access; kept for compatibility'
    )
    worker_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_APPLICANT,
        help_text='Roster status: applicant, active worker, or inactive.',
    )
    is_available = models.BooleanField(
        default=True,
        help_text='Simple roster availability toggle. Replaces time-slot availability.',
    )
    
    # Login tracking
    last_login = models.DateTimeField(null=True, blank=True)
    login_attempts = models.IntegerField(default=0)
    locked_until = models.DateTimeField(
        null=True, 
        blank=True,
        help_text='Account locked until this time after too many failed attempts'
    )
    
    # Account management
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.CharField(max_length=100, blank=True, help_text='Staff member who created account')
    notes = models.TextField(blank=True)
    follow_up_notes = models.TextField(
        blank=True,
        help_text='Roster notes / follow-up history visible to staff.',
    )
    short_profile = models.TextField(
        blank=True,
        help_text='Short self-written profile visible in the worker portal.',
    )
    long_term_career_goals = models.TextField(
        blank=True,
        help_text='Worker-entered long-term career goals.',
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Worker Account'
        verbose_name_plural = 'Worker Accounts'
    
    def __str__(self):
        return f"{self.client.full_name} - {self.phone}"

    def save(self, *args, **kwargs):
        """One flag for portal access; store phone as digits so login matches mobile keyboards."""
        from .phone_utils import normalize_login_phone

        self.is_approved = self.is_active
        if self.phone:
            d = normalize_login_phone(self.phone)
            if d:
                self.phone = d
        super().save(*args, **kwargs)
        if self.client_id and self.client.pit_stop_stage != Client.PIT_STOP_STAGE_WORKER:
            Client.objects.filter(pk=self.client_id).update(pit_stop_stage=Client.PIT_STOP_STAGE_WORKER)

    def check_pin(self, raw_pin):
        """Check if provided PIN matches stored hash"""
        from django.contrib.auth.hashers import check_password
        return check_password(raw_pin, self.pin_hash)
    
    def set_pin(self, raw_pin):
        """Set PIN with hashing"""
        from django.contrib.auth.hashers import make_password
        self.pin_hash = make_password(raw_pin)
    
    @property
    def is_locked(self):
        """Check if account is currently locked"""
        if not self.locked_until:
            return False
        from django.utils import timezone
        return timezone.now() < self.locked_until
    
    def increment_login_attempts(self):
        """Increment failed login attempts and lock if necessary"""
        self.login_attempts += 1
        if self.login_attempts >= 5:
            from django.utils import timezone
            from datetime import timedelta
            self.locked_until = timezone.now() + timedelta(minutes=30)
        self.save()
    
    def reset_login_attempts(self):
        """Reset login attempts on successful login"""
        self.login_attempts = 0
        self.locked_until = None
        from django.utils import timezone
        self.last_login = timezone.now()
        self.save()


class WorkerSessionToken(models.Model):
    """
    Persistent worker portal session token.

    IMPORTANT: Previously sessions were stored in memory (per-process). On Azure/Gunicorn,
    this causes "login loops" because the next request may hit a different worker process
    that doesn't have the in-memory session. Storing tokens in the DB makes sessions stable.
    """
    token = models.CharField(max_length=64, unique=True)
    worker_account = models.ForeignKey(
        WorkerAccount,
        on_delete=models.CASCADE,
        related_name='sessions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        return f"WorkerSessionToken({self.worker_account.phone})"


class StaffFeedback(models.Model):
    """
    Legacy anonymous-to-staff feedback from the Staff Dashboard.

    New submissions go to StaffTicket. Kept for historical admin records.
    """

    message = models.TextField(help_text='Free-text feedback from staff.')
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dashboard_feedback',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Staff Feedback (legacy)'
        verbose_name_plural = 'Staff Feedback (legacy)'

    def __str__(self):
        preview = (self.message or '').strip().replace('\n', ' ')[:60]
        return preview or f'Feedback #{self.pk}'


class StaffTicket(models.Model):
    """Staff SPA ticket / feedback issue tracking."""

    STATUS_OPEN = 'open'
    STATUS_IN_PROGRESS = 'in_progress'
    STATUS_BLOCKED = 'blocked'
    STATUS_RESOLVED = 'resolved'
    STATUS_CLOSED = 'closed'
    STATUS_CHOICES = [
        (STATUS_OPEN, 'Open'),
        (STATUS_IN_PROGRESS, 'In Progress'),
        (STATUS_BLOCKED, 'Blocked'),
        (STATUS_RESOLVED, 'Resolved'),
        (STATUS_CLOSED, 'Closed'),
    ]

    RESOLUTION_FIXED = 'fixed'
    RESOLUTION_WONTFIX = 'wontfix'
    RESOLUTION_WORKING_AS_INTENDED = 'working_as_intended'
    RESOLUTION_OBSOLETE = 'obsolete'
    RESOLUTION_DUPLICATE = 'duplicate'
    RESOLUTION_CANNOT_REPRODUCE = 'cannot_reproduce'
    RESOLUTION_NOT_REPRODUCIBLE = 'not_reproducible'
    RESOLUTION_INFEASIBLE = 'infeasible'
    RESOLUTION_CHOICES = [
        (RESOLUTION_FIXED, 'Fixed / Resolved'),
        (RESOLUTION_WONTFIX, 'WontFix (Intended Behavior)'),
        (RESOLUTION_WORKING_AS_INTENDED, 'WorkingAsIntended'),
        (RESOLUTION_OBSOLETE, 'Obsolete'),
        (RESOLUTION_DUPLICATE, 'Duplicate'),
        (RESOLUTION_CANNOT_REPRODUCE, 'CannotReproduce'),
        (RESOLUTION_NOT_REPRODUCIBLE, 'NotReproducible'),
        (RESOLUTION_INFEASIBLE, 'Infeasible'),
    ]

    PRIORITY_CHOICES = [
        ('p0', 'P0 — Critical'),
        ('p1', 'P1 — High'),
        ('p2', 'P2 — Medium'),
        ('p3', 'P3 — Low'),
        ('p4', 'P4 — Nice to have'),
    ]

    TAG_CHOICES = [
        ('idea', 'Idea'),
        ('problem', 'Problem'),
        ('request', 'Request'),
        ('frontend', 'Frontend'),
        ('backend', 'Backend'),
        ('database', 'Database'),
        ('ui', 'UI / UX'),
        ('auth', 'Auth'),
        ('classes', 'Classes'),
        ('messaging', 'Messaging'),
        ('documents', 'Documents'),
        ('other', 'Other'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(help_text='What is needed / what went wrong.')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN)
    resolution = models.CharField(max_length=30, choices=RESOLUTION_CHOICES, blank=True, default='')
    priority = models.CharField(max_length=5, choices=PRIORITY_CHOICES, default='p2')
    tags = models.JSONField(default=list, blank=True, help_text='List of tag keys, e.g. ["frontend","ui"].')
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='submitted_tickets',
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_tickets',
    )
    duplicate_of = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='duplicates',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-updated_at', '-created_at']
        verbose_name = 'Staff Ticket'
        verbose_name_plural = 'Staff Tickets'
        indexes = [
            models.Index(fields=['status', 'priority']),
            models.Index(fields=['submitted_by', 'status']),
            models.Index(fields=['assignee', 'status']),
        ]

    def __str__(self):
        return f'#{self.pk} {self.title}'

    @property
    def is_terminal(self):
        return self.status in {self.STATUS_RESOLVED, self.STATUS_CLOSED}


class StaffTicketAttachment(models.Model):
    """Screenshot or document attached to a staff ticket."""

    ticket = models.ForeignKey(StaffTicket, on_delete=models.CASCADE, related_name='attachments')
    file = models.FileField(upload_to='staff_tickets/%Y/%m/')
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ticket_attachments',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Staff Ticket Attachment'
        verbose_name_plural = 'Staff Ticket Attachments'

    def __str__(self):
        return self.original_name or f'Attachment #{self.pk}'


class WorkerDailyFeedback(models.Model):
    """One feedback entry per worker per calendar day."""

    worker_account = models.ForeignKey(
        WorkerAccount,
        on_delete=models.CASCADE,
        related_name='daily_feedback_entries',
    )
    feedback_date = models.DateField(default=timezone.localdate)
    feedback_text = models.TextField(help_text='Daily worker feedback.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-feedback_date', '-updated_at']
        verbose_name = 'Worker Daily Feedback'
        verbose_name_plural = 'Worker Daily Feedback'
        constraints = [
            models.UniqueConstraint(
                fields=['worker_account', 'feedback_date'],
                name='unique_worker_feedback_per_day',
            )
        ]
        indexes = [
            models.Index(fields=['worker_account', 'feedback_date']),
        ]

    def __str__(self):
        return f"{self.worker_account} feedback {self.feedback_date}"


class ApplicantStaleAlert(models.Model):
    """One Teams notice per applicant for a 3-week stretch with no staff outreach."""

    CHANNEL_WEBHOOK = 'webhook'
    CHANNEL_GRAPH = 'graph'
    CHANNEL_EMAIL = 'email'

    CHANNEL_CHOICES = [
        (CHANNEL_WEBHOOK, 'Teams webhook'),
        (CHANNEL_GRAPH, 'Teams Graph'),
        (CHANNEL_EMAIL, 'Teams channel email'),
    ]

    client = models.OneToOneField(
        Client,
        on_delete=models.CASCADE,
        related_name='stale_applicant_alert',
    )
    applied_for = models.CharField(max_length=200)
    days_stale = models.PositiveIntegerField()
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES, blank=True)
    notified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-notified_at']
        verbose_name = 'Applicant stale alert'
        verbose_name_plural = 'Applicant stale alerts'

    def __str__(self):
        return f'{self.client.full_name} ({self.days_stale} days)'

