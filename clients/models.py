from datetime import date
import hashlib
import secrets
from datetime import timedelta

from django.db import models
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.conf import settings
from django.utils import timezone
import logging

from .encrypted_fields import EncryptedSSNField

User = get_user_model()


def default_upload_invite_expiry():
    return timezone.now() + timedelta(days=14)


class Client(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'), 
        ('F', 'Female'), 
        ('NB', 'Non-binary'), 
        ('O', 'Other'),
        ('P', 'Prefer not to say')
    ]
    
    LANGUAGE_CHOICES = [
        ('en', 'English'), 
        ('es', 'Spanish'), 
        ('zh', 'Chinese (Mandarin/Cantonese)'),
        ('vi', 'Vietnamese'),
        ('tl', 'Tagalog/Filipino'),
        ('other', 'Other')
    ]
    
    DEMOGRAPHIC_CHOICES = [
        ('american_indian', 'American Indian or Alaska Native'),
        ('asian', 'Asian'),
        ('black', 'Black or African American'),
        ('white', 'Caucasian or White'),
        ('hispanic_latinx', 'Hispanic or Latinx'),
        ('middle_eastern', 'Middle Eastern'),
        ('pacific_islander', 'Native Hawaiian or Other Pacific Islander'),
        ('other', 'Other'),
        ('decline_state', 'Decline to State'),
        ('multiracial', 'Multiracial'),
    ]
    
    EDUCATION_CHOICES = [
        ('none', 'No formal education'),
        ('elementary', 'Elementary school'),
        ('middle', 'Middle school'),
        ('hs', 'High school diploma/GED'),
        ('some_college', 'Some college'),
        ('aa', 'Associate\'s degree (AA)'),
        ('ba', 'Bachelor\'s degree (BA/BS)'),
        ('ma', 'Master\'s degree (MA/MS)'),
        ('phd', 'Doctorate (PhD)')
    ]
    
    EMPLOYMENT_STATUS_CHOICES = [
        ('unemployed', 'Unemployed'),
        ('part_time', 'Part-time employment'),
        ('full_time', 'Full-time employment'),
        ('underemployed', 'Underemployed (seeking better job)'),
        ('student', 'Student'),
        ('other', 'Other')
    ]
    
    TRAINING_INTEREST_CHOICES = [
        ('capsa', 'CAPSA'),
        ('citybuild', 'City Build'),
        ('pit_stop', 'Pit Stop'),
        ('guard_card', 'Security Guard Card Training'),
        ('general', 'General Employment Assistance'),
    ]
    
    NEIGHBORHOOD_CHOICES = [
        ('mission', 'Mission District'),
        ('soma', 'South of Market (SoMa)'),
        ('bayview', 'Bayview-Hunters Point'),
        ('tenderloin', 'Tenderloin'),
        ('western', 'Western Addition'),
        ('other', 'Other San Francisco Area'),
        ('outside_sf', 'Outside San Francisco'),
    ]
    
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('inactive', 'Inactive'),
        ('pending', 'Pending (legacy)'),
    ]

    PIT_STOP_STAGE_APPLICANT = 'applicant'
    PIT_STOP_STAGE_ACTIVE_PARTICIPANT = 'active_participant'
    PIT_STOP_STAGE_WORKER = 'worker'
    PIT_STOP_STAGE_EXITED = 'exited'
    PIT_STOP_STAGE_WAITLISTED = 'waitlisted'

    PIT_STOP_STAGE_CHOICES = [
        (PIT_STOP_STAGE_APPLICANT, 'Applicant - Not yet accepted'),
        (PIT_STOP_STAGE_ACTIVE_PARTICIPANT, 'Active Participant'),
        (PIT_STOP_STAGE_WORKER, 'Worker (has WorkerAccount)'),
        (PIT_STOP_STAGE_EXITED, 'Exited Program'),
        (PIT_STOP_STAGE_WAITLISTED, 'Waitlisted'),
    ]

    # City Build / CBA pipeline. Drug-test result is not stored — only that
    # they are at the drug-test step. Accepted/dropped are pre-registration;
    # enrolled/arrived/completed are the 12-week CBA program.
    CITYBUILD_STAGE_GENERAL_INTEREST = 'general_interest'
    CITYBUILD_STAGE_INTERVIEW_SCHEDULED = 'interview_scheduled'
    CITYBUILD_STAGE_INTERVIEW_COMPLETED = 'interview_completed'
    CITYBUILD_STAGE_DRUG_TEST = 'drug_test'
    CITYBUILD_STAGE_IN_THE_RUNNING = 'in_the_running'
    CITYBUILD_STAGE_WAITLISTED = 'waitlisted'
    CITYBUILD_STAGE_ACCEPTED = 'accepted'
    CITYBUILD_STAGE_DROPPED = 'dropped'
    CITYBUILD_STAGE_ENROLLED = 'enrolled'
    CITYBUILD_STAGE_ARRIVED = 'arrived'
    CITYBUILD_STAGE_COMPLETED = 'completed'

    CITYBUILD_STAGE_CHOICES = [
        (CITYBUILD_STAGE_GENERAL_INTEREST, 'General interest'),
        (CITYBUILD_STAGE_INTERVIEW_SCHEDULED, 'Interview scheduled'),
        (CITYBUILD_STAGE_INTERVIEW_COMPLETED, 'Interview completed'),
        (CITYBUILD_STAGE_DRUG_TEST, 'Drug test'),
        (CITYBUILD_STAGE_IN_THE_RUNNING, 'In the running — file submission'),
        (CITYBUILD_STAGE_WAITLISTED, 'Waitlisted'),
        (CITYBUILD_STAGE_ACCEPTED, 'Accepted (pre-registration)'),
        (CITYBUILD_STAGE_DROPPED, 'Dropped (pre-registration)'),
        (CITYBUILD_STAGE_ENROLLED, 'Enrolled (CBA 12-week)'),
        (CITYBUILD_STAGE_ARRIVED, 'Arrived (CBA 12-week)'),
        (CITYBUILD_STAGE_COMPLETED, 'Completed (CBA 12-week)'),
    ]
    CITYBUILD_PRE_REGISTRATION_STAGES = {
        CITYBUILD_STAGE_GENERAL_INTEREST,
        CITYBUILD_STAGE_INTERVIEW_SCHEDULED,
        CITYBUILD_STAGE_INTERVIEW_COMPLETED,
        CITYBUILD_STAGE_DRUG_TEST,
        CITYBUILD_STAGE_IN_THE_RUNNING,
        CITYBUILD_STAGE_WAITLISTED,
        CITYBUILD_STAGE_ACCEPTED,
        CITYBUILD_STAGE_DROPPED,
    }
    CITYBUILD_CBA_STAGES = {
        CITYBUILD_STAGE_ENROLLED,
        CITYBUILD_STAGE_ARRIVED,
        CITYBUILD_STAGE_COMPLETED,
    }

    # Personal Information
    first_name = models.CharField(max_length=50)
    middle_name = models.CharField(max_length=50, blank=True, null=True)
    last_name = models.CharField(max_length=50)
    dob = models.DateField(blank=True, null=True)
    ssn = EncryptedSSNField(blank=True, null=True)
    ssn_last4 = models.CharField(max_length=4, blank=True, default='', db_index=True)
    ssn_key_id = models.CharField(max_length=32, blank=True, default='')
    phone = models.CharField(max_length=20)
    sms = models.BooleanField(
        default=True,
        db_index=True,
        verbose_name='SMS',
        help_text=(
            'Checked people are included when staff sends a text to everyone. '
            'Uncheck to leave this person out of future texts.'
        ),
    )
    email = models.EmailField(blank=True, null=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)

    # Address
    address = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=50, blank=True, null=True)
    zip_code = models.CharField(max_length=20, blank=True, null=True)
    
    # San Francisco Residency & Background
    sf_resident = models.CharField(max_length=10, choices=[('yes', 'Yes'), ('no', 'No')], default='yes')
    neighborhood = models.CharField(max_length=20, choices=NEIGHBORHOOD_CHOICES, default='other')
    neighborhood_other = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        help_text='Neighborhood or city typed in when the list does not cover it.',
    )
    demographic_info = models.CharField(max_length=20, choices=DEMOGRAPHIC_CHOICES, default='other')
    language = models.CharField(max_length=10, choices=LANGUAGE_CHOICES, default='en')
    language_other = models.CharField(max_length=50, blank=True, null=True)
    highest_degree = models.CharField(max_length=20, choices=EDUCATION_CHOICES, default='none')
    
    # Employment & Training
    employment_status = models.CharField(max_length=20, choices=EMPLOYMENT_STATUS_CHOICES, default='unemployed')
    training_interest = models.CharField(max_length=20, choices=TRAINING_INTEREST_CHOICES, default='general')
    referral_source = models.CharField(max_length=20, choices=[
        ('friend', 'Friend or family member'),
        ('social_media', 'Social media'),
        ('website', 'Website search'),
        ('job_center', 'Job center/Workforce development'),
        ('community_org', 'Community organization'),
        ('walk_in', 'Walk-in visit'),
        ('other', 'Other')
    ], default='other')
    additional_notes = models.TextField(blank=True, null=True)
    
    # Resume & Documents
    resume = models.FileField(upload_to='resumes/', blank=True, null=True, help_text='Upload client resume')
    
    # Status & Tracking
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    staff_name = models.CharField(max_length=100, blank=True, null=True)
    pit_stop_stage = models.CharField(
        max_length=30,
        choices=PIT_STOP_STAGE_CHOICES,
        default=PIT_STOP_STAGE_APPLICANT,
        help_text='Pit Stop lifecycle stage used to protect applicants, active participants, workers, and exited clients.',
    )
    citybuild_stage = models.CharField(
        max_length=32,
        choices=CITYBUILD_STAGE_CHOICES,
        default=CITYBUILD_STAGE_GENERAL_INTEREST,
        db_index=True,
        help_text=(
            'City Build pipeline. Accepted/dropped are pre-registration. '
            'Enrolled/arrived/completed are the CBA 12-week program. '
            'Drug-test result is not stored.'
        ),
    )
    
    # Program Completion & Job Placement Tracking
    program_start_date = models.DateField(blank=True, null=True, help_text="Date when client started their program")
    program_completed_date = models.DateField(blank=True, null=True, help_text="Date when client completed their program")
    job_placed = models.BooleanField(default=False, help_text="Was client placed in a job after program completion?")
    job_placement_date = models.DateField(blank=True, null=True, help_text="Date when client was placed in job")
    job_title = models.CharField(max_length=100, blank=True, null=True, help_text="Job title/position client was placed in")
    job_company = models.CharField(max_length=100, blank=True, null=True, help_text="Company where client was placed")
    job_hourly_wage = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True, help_text="Hourly wage for placed job")

    # CityBuild file packet (optional staff sign-off — not required for intake)
    citybuild_files_confirmed = models.BooleanField(
        default=False,
        help_text='Staff confirmed City Build file packet reviewed (optional).',
    )
    citybuild_files_confirmed_by = models.CharField(max_length=100, blank=True, default='')
    citybuild_files_confirmed_at = models.DateTimeField(blank=True, null=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Client'
        verbose_name_plural = 'Clients'

    def __str__(self):
        parts = [self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        return " ".join(parts)

    def save(self, *args, **kwargs):
        update_fields = kwargs.get('update_fields')
        ssn_is_being_saved = update_fields is None or 'ssn' in update_fields
        # Resume/staff-name-only saves must not touch SSN. Production has no
        # encryption keys; reading or rewriting that column must not take
        # document upload or a staff PATCH down with it.
        if ssn_is_being_saved:
            if self.ssn:
                digits = ''.join(character for character in self.ssn if character.isdigit())
                self.ssn_last4 = digits[-4:] if len(digits) >= 4 else ''
                self.ssn_key_id = str(getattr(settings, 'SSN_ACTIVE_KEY_ID', 'v1'))
            else:
                self.ssn_last4 = ''
                self.ssn_key_id = ''
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {'ssn_last4', 'ssn_key_id'}
        return super().save(*args, **kwargs)
    
    @property
    def full_name(self):
        parts = [self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        return " ".join(parts)
    
    @property
    def age(self):
        if not self.dob:
            return None
        from datetime import date
        today = date.today()
        return today.year - self.dob.year - ((today.month, today.day) < (self.dob.month, self.dob.day))
    
    @property
    def is_sf_resident(self):
        return self.sf_resident == 'yes'
    
    @property
    def has_resume(self):
        return bool(self.resume)
    
    @property
    def case_notes_count(self):
        return self.casenotes.count()

    @property
    def case_notes(self):
        return self.casenotes
    
    @property
    def documents_count(self):
        return self.documents.count()
    
    def generate_resume_sas_url(self, expiry_minutes=15):
        """Generate a signed Azure SAS URL for resume download.
        Raises FileNotFoundError if blob is missing from Azure.
        """
        if not self.resume:
            return None
        from .storage import generate_document_sas_url
        return generate_document_sas_url(self.resume.name, expiry_minutes=expiry_minutes)
    
    @property
    def resume_download_url(self):
        """Generate secure download URL for resume. Returns None if file missing."""
        if not self.resume:
            return None
        try:
            return self.generate_resume_sas_url()
        except FileNotFoundError:
            return None
        except Exception as exc:
            logging.getLogger('clients').error('SAS failed for Client %s resume: %s', self.pk, exc)
            return None
    
    def get_resume_file_type(self):
        """Determine file type for preview purposes."""
        if not self.resume:
            return None
        filename = self.resume.name.lower()
        if filename.endswith('.pdf'):
            return 'pdf'
        elif any(filename.endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
            return 'image'
        elif filename.endswith('.doc') or filename.endswith('.docx'):
            return 'word'
        else:
            return 'other'


class CityBuildFileChecklist(Client):
    """Admin-only proxy: City Build clients and their file packet checklist."""

    class Meta:
        proxy = True
        verbose_name = 'City Build file checklist'
        verbose_name_plural = 'City Build file checklists'


class CaseNote(models.Model):
    """Case notes for tracking client interactions and progress"""
    
    NOTE_TYPE_CHOICES = [
        ('intake', 'Intake Meeting'),
        ('follow_up', 'Follow-up Call/Visit'),
        ('training', 'Training Progress'),
        ('job_search', 'Job Search Support'),
        ('placement', 'Job Placement'),
        ('barrier', 'Barrier Assessment'),
        ('referral', 'Referral to Service'),
        ('general', 'General Note')
    ]
    
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='casenotes')
    staff_member = models.CharField(max_length=100, help_text='Staff member who created this note')
    note_type = models.CharField(max_length=20, choices=NOTE_TYPE_CHOICES, default='general')
    content = models.TextField(help_text='Case note content')
    next_steps = models.TextField(blank=True, null=True, help_text='Next steps or action items')
    follow_up_date = models.DateField(blank=True, null=True, help_text='When to follow up')
    note_date = models.DateField(
        default=date.today,
        help_text='Date the interaction happened (use for retroactive entry).',
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Case Note'
        verbose_name_plural = 'Case Notes'
    
    def save(self, *args, **kwargs):
        if not self.note_date:
            if self.created_at:
                self.note_date = self.created_at.date()
            else:
                from django.utils.timezone import localdate
                self.note_date = localdate()
        super().save(*args, **kwargs)

    @property
    def service_date(self):
        """Date shown on timelines and reports."""
        return self.note_date

    def __str__(self):
        date_label = self.note_date.strftime('%m/%d/%Y') if self.note_date else '—'
        return f"{self.client.full_name} - {self.note_type} - {date_label}"
    
    @property
    def is_overdue_followup(self):
        if not self.follow_up_date:
            return False
        from datetime import date
        return date.today() > self.follow_up_date


class Document(models.Model):
    """Client document storage with Azure Blob Storage integration"""

    DOC_TYPE_CHOICES = [
        ('resume', 'Resume'),
        ('sf_residency', 'Proof of SF Residency'),
        ('hs_diploma', 'High School Diploma / GED'),
        ('id', 'Government ID'),
        ('photo_release', 'Photo Release Form'),
        ('employment_proof', 'Proof of Employment'),
        ('self_attestation', 'Employment Self-Attestation'),
        ('intake', 'Intake Form'),
        ('consent', 'Consent Form'),
        ('certificate', 'Certificate/Credential'),
        ('reference', 'Reference Letter'),
        ('cb_application', 'CityBuild Application'),
        ('cb_roi', 'Release of Information'),
        ('cb_tabe', 'TABE'),
        ('cb_parq', 'Par-Q / Doc Clearance'),
        ('cb_iep', 'IEP'),
        ('cb_ssn_card', 'Social Security Card'),
        ('cb_drug_test', 'Drug Test'),
        ('cb_safety', 'Safety Form'),
        ('cb_covid_vax', 'COVID Vaccination'),
        ('cb_po', 'PO'),
        ('cb_besi', 'BESI'),
        ('cb_jrt_eval', 'JRT Eval'),
        ('cb_rights', 'Rights & Responsibilities'),
        ('cb_lou', 'Letter of Understanding & Agreement'),
        ('cb_interview', 'Interview Sheet'),
        ('cb_emp_edu_verify', 'Employment & Education Verification'),
        ('cb_support_svc', 'Supportive Service Determination'),
        ('other', 'Other Document'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='documents')
    title = models.CharField(max_length=255, help_text='Document title or description')
    doc_type = models.CharField(max_length=20, choices=DOC_TYPE_CHOICES, default='other')
    file = models.FileField(upload_to='documents/', help_text='Upload document file')

    # Metadata
    file_size = models.PositiveIntegerField(null=True, blank=True, help_text='File size in bytes')
    content_type = models.CharField(max_length=100, blank=True, null=True)
    uploaded_by = models.CharField(max_length=100, help_text='Staff member who uploaded this document')
    notes = models.TextField(blank=True, null=True, help_text='Additional notes about this document')

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Document'
        verbose_name_plural = 'Documents'

    def __str__(self):
        return f"{self.client.full_name} - {self.title}"

    def save(self, *args, **kwargs):
        """Auto-populate file metadata on save and optionally verify upload."""
        is_new_file = False
        try:
            if self.file:
                self.file_size = self.file.size
                self.content_type = getattr(self.file.file, 'content_type', None)
                is_new_file = True
        except Exception:
            pass
        super().save(*args, **kwargs)

        # Blob existence verification adds network round trips (HEAD checks).
        # Keep it opt-in so concurrent signups/uploads stay fast.
        should_verify = getattr(settings, 'VERIFY_UPLOAD_ON_SAVE', False)
        if is_new_file and self.file and should_verify:
            try:
                from .storage import verify_upload
                if verify_upload(self.file.name):
                    logging.getLogger('clients').info(
                        'Document %s uploaded and verified in Azure: %s', self.pk, self.file.name
                    )
                else:
                    logging.getLogger('clients').warning(
                        'Document %s saved but blob NOT found in Azure: %s', self.pk, self.file.name
                    )
            except Exception as exc:
                logging.getLogger('clients').warning(
                    'Document %s upload verification skipped: %s', self.pk, exc
                )

    def generate_sas_download_url(self, expiry_minutes=15):
        """Generate a signed Azure SAS URL for direct download."""
        if not self.file:
            return None
        from .storage import generate_document_sas_url
        return generate_document_sas_url(self.file.name, expiry_minutes=expiry_minutes)

    @property
    def blob_missing(self):
        """Check if the file is missing from Azure Storage."""
        if not self.file:
            return True
        try:
            from .storage import blob_exists
            return blob_exists(self.file.name) is None
        except Exception:
            return True

    @property
    def file_size_mb(self):
        """Return file size in MB"""
        if self.file_size:
            return round(self.file_size / (1024 * 1024), 2)
        return 0

    @property
    def download_url(self):
        """Generate secure download URL. Returns API fallback route if SAS fails."""
        if not self.file:
            return None
        try:
            return self.generate_sas_download_url()
        except FileNotFoundError:
            return None
        except Exception:
            return reverse('document-download', kwargs={'pk': self.pk})
    
    def get_file_type(self):
        """Determine file type for preview purposes."""
        if not self.file:
            return None
        filename = self.file.name.lower()
        if filename.endswith('.pdf'):
            return 'pdf'
        elif any(filename.endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']):
            return 'image'
        elif filename.endswith('.doc') or filename.endswith('.docx'):
            return 'word'
        else:
            return 'other'


class DocumentUploadInvite(models.Model):
    """Revocable, document-scoped bearer link for client self-upload."""

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='document_upload_invites')
    token_hash = models.CharField(max_length=64, unique=True)
    token_prefix = models.CharField(max_length=12, db_index=True)
    allowed_doc_types = models.JSONField(default=list)
    expires_at = models.DateTimeField(default=default_upload_invite_expiry, db_index=True)
    max_uploads = models.PositiveSmallIntegerField(default=20)
    upload_count = models.PositiveSmallIntegerField(default=0)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='document_upload_invites_created',
    )
    revoked_at = models.DateTimeField(blank=True, null=True)
    last_used_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['client', 'expires_at'], name='docinvite_client_exp_idx'),
        ]

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode('utf-8')).hexdigest()

    @classmethod
    def issue(cls, *, client, allowed_doc_types, created_by=None, expires_at=None):
        raw_token = secrets.token_urlsafe(32)
        invite = cls.objects.create(
            client=client,
            token_hash=cls.hash_token(raw_token),
            token_prefix=raw_token[:12],
            allowed_doc_types=list(dict.fromkeys(allowed_doc_types)),
            created_by=created_by,
            expires_at=expires_at or default_upload_invite_expiry(),
        )
        return invite, raw_token

    @property
    def is_usable(self):
        # Links stay valid until staff revokes them. Expiry dates were cutting
        # people off while they were still gathering documents.
        return self.revoked_at is None and self.upload_count < self.max_uploads

    def __str__(self):
        return f'Document upload for {self.client.full_name} ({self.token_prefix}…)'


class PitStopApplication(models.Model):
    """Application details for the Pit Stop Program"""

    # Employment type choices (stored as JSONField array in employment_desired)
    EMPLOYMENT_DESIRED_CHOICES = [
        ('full_time', 'Full-time'),
        ('part_time', 'Part-time'),
        ('relief_list', 'Relief List'),
    ]

    # Where an application sits in review. This replaces the paper stack: staff
    # triage here first, and only accepted people get a Pit Stop stage change.
    REVIEW_NEW = 'new'
    REVIEW_INTERVIEWED = 'interviewed'
    REVIEW_MAYBE = 'maybe'
    REVIEW_MOVING_FORWARD = 'moving_forward'
    REVIEW_NOT_MOVING_FORWARD = 'not_moving_forward'
    REVIEW_STATUS_CHOICES = [
        (REVIEW_NEW, 'New - needs review'),
        (REVIEW_INTERVIEWED, 'Interviewed'),
        (REVIEW_MAYBE, 'Maybe'),
        (REVIEW_MOVING_FORWARD, 'Moving forward'),
        (REVIEW_NOT_MOVING_FORWARD, 'Not moving forward'),
    ]
    
    # Shift time slots used in weekly_schedule JSONField
    # Frontend uses: '7-4', '8-5', '9-6', '10-7', '11-8', '12-9', '18-3', '21-6', '23-8'

    # Link to client
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='pitstop_applications')

    # Legal + veteran
    can_work_us = models.BooleanField(default=False)
    is_veteran = models.BooleanField(default=False)

    # Position and start
    position_applied_for = models.CharField(max_length=100)
    available_start_date = models.DateField(blank=True, null=True)
    employment_desired = models.JSONField(
        default=list,
        help_text='Employment types desired: ["full_time", "part_time", "relief_list"] - can select multiple'
    )

    # Weekly availability: store schedule for each day with time preferences
    weekly_schedule = models.JSONField(
        default=dict, 
        help_text='Weekly schedule: {"Mon": ["7-4", "8-5"], "Tue": ["9-5"], ...} - each day can have multiple time slots'
    )

    # Employment history — same blocks as the paper FY 26-27 application (up to two jobs).
    # Resume is still required; this is the typed copy staff can print and review.
    employment_history = models.JSONField(
        default=list,
        help_text=(
            'Up to two jobs: company_name, dates_of_employment, city, state, '
            'manager_name, manager_phone, job_title, responsibilities.'
        ),
    )

    # Education — structured like the paper form, plus a free-text fallback.
    high_school_name = models.CharField(max_length=200, blank=True, default='')
    high_school_city = models.CharField(max_length=100, blank=True, default='')
    high_school_state = models.CharField(max_length=50, blank=True, default='')
    post_secondary_name = models.CharField(max_length=200, blank=True, default='')
    post_secondary_city = models.CharField(max_length=100, blank=True, default='')
    post_secondary_state = models.CharField(max_length=50, blank=True, default='')
    education_history = models.TextField(blank=True, null=True)

    # Screening questions — make sure applicants know this is a workforce program, not a job.
    what_is_pit_stop = models.TextField(
        blank=True,
        default='',
        help_text='In your own words, what is the Pit Stop program?',
    )
    why_participate = models.TextField(
        blank=True,
        default='',
        help_text='Why do you want to participate in Pit Stop?',
    )
    goals_after_program = models.TextField(
        blank=True,
        default='',
        help_text='What goals do you have after completing the Pit Stop workforce program?',
    )
    how_program_supports_goals = models.TextField(
        blank=True,
        default='',
        help_text='How can this program support your long-term professional goals in joining the workforce?',
    )

    # Typed signature stands in for the paper signature line.
    signature_name = models.CharField(max_length=200, blank=True, default='')
    signed_on = models.DateField(blank=True, null=True)

    # Review pipeline — staff-only, never set by the applicant.
    review_status = models.CharField(
        max_length=30,
        choices=REVIEW_STATUS_CHOICES,
        default=REVIEW_NEW,
        db_index=True,
    )
    interviewed_on = models.DateField(blank=True, null=True)
    review_notes = models.TextField(
        blank=True,
        default='',
        help_text='What used to get written on the paper application.',
    )
    reviewed_by = models.CharField(max_length=150, blank=True, default='')
    review_updated_at = models.DateTimeField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Pit Stop Application'
        verbose_name_plural = 'Pit Stop Applications'

    def __str__(self):
        return f"PitStop Application - {self.client.full_name} - {self.position_applied_for}"
    
    @property
    def available_days_list(self):
        """Get list of days that have any time slots available"""
        if not self.weekly_schedule:
            return []
        return [day for day, times in self.weekly_schedule.items() if times]
    
    def get_times_for_day(self, day):
        """Get list of time slots for a specific day"""
        return self.weekly_schedule.get(day, [])

    @property
    def applicant_age(self):
        """Read off the client so it can never go stale."""
        return self.client.age

    @property
    def area_code(self):
        """First three digits of the applicant's phone, for a read on where they live."""
        from .phone_utils import phone_digits

        digits = phone_digits(self.client.phone or '')
        if len(digits) == 11 and digits.startswith('1'):
            digits = digits[1:]
        return digits[:3] if len(digits) == 10 else ''

    @property
    def has_resume(self):
        """A resume replaces the work history questions, so reviewers need to see it."""
        if self.client.resume:
            return True
        return self.client.documents.filter(doc_type='resume').exclude(file='').exists()

    @property
    def resume_file(self):
        if self.client.resume:
            return self.client.resume
        doc = self.client.documents.filter(doc_type='resume').exclude(file='').order_by('-created_at').first()
        return doc.file if doc else None


class JobPlacement(models.Model):
    """Tracks client job placement outcomes and who logged them."""

    WORK_TYPE_CHOICES = [
        ('full_time', 'Full-time'),
        ('part_time', 'Part-time'),
        ('contract', 'Contract'),
    ]

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='job_placements')
    employer = models.CharField(max_length=150)
    work_type = models.CharField(max_length=20, choices=WORK_TYPE_CHOICES)
    job_title = models.CharField(max_length=120, blank=True, null=True)
    hourly_rate = models.DecimalField(max_digits=8, decimal_places=2, blank=True, null=True)
    start_date = models.DateField()
    employer_address = models.CharField(max_length=255, blank=True, null=True)
    notes = models.TextField(blank=True, null=True)

    created_by_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='logged_job_placements',
    )
    created_by_name = models.CharField(max_length=100, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-start_date', '-created_at']
        verbose_name = 'Job Placement'
        verbose_name_plural = 'Job Placements'

    def __str__(self):
        return f"{self.client.full_name} @ {self.employer} ({self.start_date})"


# Import extended models for worker dispatch system
from .models_extensions import (
    WorkSite,
)
