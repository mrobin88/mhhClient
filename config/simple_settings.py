"""
Simple Django settings without django-environ dependency
"""

import os
from pathlib import Path
import logging

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv('SECRET_KEY', 'django-insecure-fallback-key-change-in-production')

# Comma-separated rotation keyring, for example:
# SSN_ENCRYPTION_KEYS=v1:base64-fernet-key,v2:base64-fernet-key
SSN_ACTIVE_KEY_ID = os.getenv('SSN_ACTIVE_KEY_ID', 'v1')
SSN_ENCRYPTION_KEYS = {}
for key_entry in filter(None, os.getenv('SSN_ENCRYPTION_KEYS', '').split(',')):
    key_id, separator, key_value = key_entry.partition(':')
    if separator and key_id and key_value:
        SSN_ENCRYPTION_KEYS[key_id] = key_value

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

DB_CONN_MAX_AGE = int(os.getenv('DB_CONN_MAX_AGE', '60'))
DB_CONNECT_TIMEOUT = int(os.getenv('DB_CONNECT_TIMEOUT', '10'))

if not DEBUG and SECRET_KEY == 'django-insecure-fallback-key-change-in-production':
    logging.getLogger('django.security').warning(
        'Using fallback SECRET_KEY in production mode. Set SECRET_KEY env as soon as possible.'
    )
    if os.getenv('REQUIRE_STRONG_SECRET_KEY', 'false').lower() == 'true':
        raise RuntimeError('SECRET_KEY must be configured in production.')

ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', 'localhost,127.0.0.1,169.254.130.2,mhh-client-backend-cuambzgeg3dfbphd.centralus-01.azurewebsites.net').split(',')

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'django_filters',
    'users.apps.UsersConfig',
    'clients',
    'careerclimb',
    'barcodes.apps.BarcodesConfig',
    'profiles.apps.ProfilesConfig',
    'corsheaders',
    'storages',  # Django-storages for Azure Blob Storage
]

# Custom user model
AUTH_USER_MODEL = 'users.StaffUser'

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'config.middleware.RequestLoggingMiddleware',
    'config.middleware.AdminExceptionDiagnosticsMiddleware',
]

# Superusers see exception details on /admin/ 500 responses (also logged).
ADMIN_SHOW_EXCEPTION_DETAILS = os.getenv('ADMIN_SHOW_EXCEPTION_DETAILS', 'true').lower() == 'true'

# CORS configuration
if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = True
else:
    cors_origins = os.getenv('CORS_ALLOWED_ORIGINS', '')
    CORS_ALLOWED_ORIGINS = cors_origins.split(',') if cors_origins else []
    # Accept all Azure Static Web Apps subdomains (e.g., with/without shard like .1.)
    # NOTE: Use single escaping in raw strings. `\\.` would match a literal backslash.
    CORS_ALLOWED_ORIGIN_REGEXES = [
        r"^https://.*\.azurestaticapps\.net$",
        r"^https://.*\.azurewebsites\.net$",
    ]
    CORS_ALLOW_CREDENTIALS = True
    CORS_ALLOW_HEADERS = list(set([
        'accept', 'accept-encoding', 'authorization', 'content-type', 'dnt', 'origin', 'user-agent', 'x-csrftoken', 'x-requested-with'
    ]))

# CSRF trusted origins (comma-separated list in env)
csrf_origins = os.getenv('CSRF_TRUSTED_ORIGINS', '')
if csrf_origins:
    CSRF_TRUSTED_ORIGINS = [o.strip() for o in csrf_origins.split(',') if o.strip()]
else:
    # Defaults suitable for production deployment (no wildcards — Django requires exact origins)
    CSRF_TRUSTED_ORIGINS = [
        'https://mhh-client-backend-cuambzgeg3dfbphd.centralus-01.azurewebsites.net',
        'https://blue-glacier-0c5f06410.3.azurestaticapps.net',
    ]

# Staff SPA on azurestaticapps.net calls API on azurewebsites.net — cookies must be cross-site.
if not DEBUG:
    SESSION_COOKIE_SAMESITE = 'None'
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SAMESITE = 'None'
    CSRF_COOKIE_SECURE = True

# Staff keep the dashboard open all day. Refresh the session on every request so
# nobody is signed out mid-task; the clock only runs while they are away.
SESSION_COOKIE_AGE = int(os.getenv('SESSION_COOKIE_AGE_SECONDS', 60 * 60 * 24 * 14))
SESSION_SAVE_EVERY_REQUEST = True
LOGIN_URL = '/admin/login/'

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'config' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Database
DATABASE_URL = os.getenv('DATABASE_URL')
if DATABASE_URL and DATABASE_URL.startswith('postgres://'):
    # Parse DATABASE_URL
    import urllib.parse as urlparse
    url = urlparse.urlparse(DATABASE_URL)
    host = url.hostname or ''
    # Decide SSL mode: disable for localhost, require otherwise; allow override via env
    default_sslmode = 'disable' if host in ('localhost', '127.0.0.1') else 'require'
    sslmode = os.getenv('DATABASE_SSLMODE', default_sslmode)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': url.path[1:],
            'USER': url.username,
            'PASSWORD': url.password,
            'HOST': url.hostname,
            'PORT': url.port or 5432,
            'CONN_MAX_AGE': DB_CONN_MAX_AGE,
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'sslmode': sslmode,
                'connect_timeout': DB_CONNECT_TIMEOUT,
            },
        }
    }
elif os.getenv('DATABASE_PASSWORD'):
    # Use PostgreSQL with individual environment variables
    host = os.getenv('DATABASE_HOST', 'mhh-client-postgres.postgres.database.azure.com')
    default_sslmode = 'disable' if host in ('localhost', '127.0.0.1') else 'require'
    sslmode = os.getenv('DATABASE_SSLMODE', default_sslmode)
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': os.getenv('DATABASE_NAME', 'mhh_client_db'),
            'USER': os.getenv('DATABASE_USER', 'mhhsupport'),
            'PASSWORD': os.getenv('DATABASE_PASSWORD'),
            'HOST': host,
            'PORT': os.getenv('DATABASE_PORT', '5432'),
            'CONN_MAX_AGE': DB_CONN_MAX_AGE,
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': {
                'sslmode': sslmode,
                'connect_timeout': DB_CONNECT_TIMEOUT,
            },
        }
    }
else:
    # Fallback to SQLite for local testing
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

# Internationalization (USE_TZ=True: DB is UTC, admin/UI is Pacific)
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'America/Los_Angeles'
USE_I18N = True
USE_L10N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
# Use non-manifest storage for development to avoid missing manifest errors
# For production, ensure collectstatic is run during deployment
if os.getenv('DEBUG', 'False').lower() == 'true':
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'
else:
    STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'

# Static delivery tuning (helps admin asset waterfalls with long-lived caching)
WHITENOISE_MAX_AGE = int(os.getenv('WHITENOISE_MAX_AGE', '31536000'))
WHITENOISE_KEEP_ONLY_HASHED_FILES = os.getenv('WHITENOISE_KEEP_ONLY_HASHED_FILES', 'true').lower() == 'true'

# Media files - Azure Blob Storage for production, local for dev
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Azure Blob Storage configuration for file uploads
if os.getenv('AZURE_ACCOUNT_NAME') and os.getenv('AZURE_ACCOUNT_KEY'):
    AZURE_ACCOUNT_NAME = os.getenv('AZURE_ACCOUNT_NAME')
    AZURE_ACCOUNT_KEY = os.getenv('AZURE_ACCOUNT_KEY')
    AZURE_CONTAINER = os.getenv('AZURE_CONTAINER', 'client-docs')
    AZURE_CUSTOM_DOMAIN = f'{AZURE_ACCOUNT_NAME}.blob.core.windows.net'

    # Django 5.x uses STORAGES; also set legacy DEFAULT_FILE_STORAGE for compatibility
    DEFAULT_FILE_STORAGE = 'clients.storage.AzurePrivateStorage'
    STORAGES = {
        "default": {
            "BACKEND": "clients.storage.AzurePrivateStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if os.getenv('DEBUG', 'False').lower() != 'true'
            else "whitenoise.storage.CompressedStaticFilesStorage",
        },
    }
else:
    DEFAULT_FILE_STORAGE = 'django.core.files.storage.FileSystemStorage'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Email configuration (Microsoft 365 / Office 365)
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.getenv('EMAIL_HOST', 'smtp.office365.com')
EMAIL_PORT = int(os.getenv('EMAIL_PORT', '587'))
EMAIL_USE_TLS = os.getenv('EMAIL_USE_TLS', 'True').lower() == 'true'
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER', 'noreply@missionhiringhall.org')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.getenv('DEFAULT_FROM_EMAIL', 'noreply@missionhiringhall.org')
SERVER_EMAIL = DEFAULT_FROM_EMAIL
SUPPORT_EMAIL = os.getenv('SUPPORT_EMAIL', 'info@missionhiringhall.org')
# Employer requests, access fees and event requests (profiles app)
EMPLOYER_ALERT_EMAIL = os.getenv('EMPLOYER_ALERT_EMAIL', 'info@missionhiringhall.org')

# Case note alert email (fallback if staff member email not found)
CASE_NOTE_ALERT_EMAIL = os.getenv('CASE_NOTE_ALERT_EMAIL', None)

# File upload verification: disable by default for faster concurrent signups.
# Enable only when diagnosing storage consistency issues.
VERIFY_UPLOAD_ON_SAVE = os.getenv('VERIFY_UPLOAD_ON_SAVE', 'false').lower() == 'true'

# Pit Stop application submission alerts (comma-separated recipients)
PITSTOP_APPLICATION_ALERT_EMAILS = os.getenv(
    'PITSTOP_APPLICATION_ALERT_EMAILS',
    'pitstop@missionhiringhall.org',
)

# Azure Communication Services SMS
AZURE_COMMUNICATION_CONNECTION_STRING = os.getenv('AZURE_COMMUNICATION_CONNECTION_STRING', '')
AZURE_COMMUNICATION_SMS_FROM = os.getenv('AZURE_COMMUNICATION_SMS_FROM', '')
SMS_FOLLOWUP_ENABLED = os.getenv('SMS_FOLLOWUP_ENABLED', 'false').lower() == 'true'
# Separate switch on purpose: class confirmations can be proven in production
# without also turning on the 30/60/90/120-day follow-up blasts.
SMS_CLASS_CONFIRMATION_ENABLED = os.getenv('SMS_CLASS_CONFIRMATION_ENABLED', 'false').lower() == 'true'
# Thank-you text after someone submits a Pit Stop application (2–3 week review window).
SMS_PITSTOP_APPLICATION_ENABLED = os.getenv('SMS_PITSTOP_APPLICATION_ENABLED', 'true').lower() == 'true'
# Text people who scan their barcode at the door to ask why they came in.
SMS_CHECKIN_REASON_ENABLED = os.getenv('SMS_CHECKIN_REASON_ENABLED', 'false').lower() == 'true'
# Wallet cards for client barcodes. Each button stays hidden until its values are set.
APPLE_WALLET_PASS_TYPE_ID = os.getenv('APPLE_WALLET_PASS_TYPE_ID', '')
APPLE_WALLET_TEAM_ID = os.getenv('APPLE_WALLET_TEAM_ID', '')
APPLE_WALLET_P12_BASE64 = os.getenv('APPLE_WALLET_P12_BASE64', '')
APPLE_WALLET_P12_PASSWORD = os.getenv('APPLE_WALLET_P12_PASSWORD', '')
GOOGLE_WALLET_ISSUER_ID = os.getenv('GOOGLE_WALLET_ISSUER_ID', '')
GOOGLE_WALLET_KEY_BASE64 = os.getenv('GOOGLE_WALLET_KEY_BASE64', '')
# Shared secret on the ACS Event Grid webhook URL (?token=). Required in production.
SMS_INBOUND_WEBHOOK_SECRET = os.getenv('SMS_INBOUND_WEBHOOK_SECRET', '')
# Front-desk number included on class signup and class-change texts.
MHH_PUBLIC_PHONE = os.getenv('MHH_PUBLIC_PHONE', '(415) 626-1919')
SMS_INTERNAL_ONLY = os.getenv('SMS_INTERNAL_ONLY', 'false').lower() == 'true'
SMS_APPEND_COMPLIANCE_FOOTER = os.getenv('SMS_APPEND_COMPLIANCE_FOOTER', 'true').lower() == 'true'
SMS_COMPLIANCE_FOOTER = os.getenv('SMS_COMPLIANCE_FOOTER', ' Reply STOP to opt out.')
SMS_FORCE_EMAIL_BACKUP = os.getenv('SMS_FORCE_EMAIL_BACKUP', 'true').lower() == 'true'
SMS_FOLLOWUP_CHECKPOINT_DAYS = [
    int(day.strip())
    for day in os.getenv('SMS_FOLLOWUP_CHECKPOINT_DAYS', '30,60,90,120').split(',')
    if day.strip().isdigit()
]
SMS_FOLLOWUP_WINDOW_DAYS = int(os.getenv('SMS_FOLLOWUP_WINDOW_DAYS', '1'))
SMS_FOLLOWUP_START_FIELD = os.getenv('SMS_FOLLOWUP_START_FIELD', 'created_at')
# Worker geofence threshold for clock in/out (200 yards ~= 183 meters).
WORKER_CLOCK_GEOFENCE_METERS = int(os.getenv('WORKER_CLOCK_GEOFENCE_METERS', '183'))
# Net paid hours below this flag a shift as "short" (possible early departure).
WORKER_SHORT_SHIFT_HOURS = float(os.getenv('WORKER_SHORT_SHIFT_HOURS', '7.0'))
WORKER_MAX_SHIFT_HOURS = float(os.getenv('WORKER_MAX_SHIFT_HOURS', '8.0'))

# Teams: 3-week applicant outreach digest (MHH ALL STAFF team).
# Posts via webhook, Graph, or email to the team's channel address.
TEAMS_STALE_ALERTS_ENABLED = os.getenv('TEAMS_STALE_ALERTS_ENABLED', 'false').lower() == 'true'
TEAMS_STALE_APPLICANT_DAYS = int(os.getenv('TEAMS_STALE_APPLICANT_DAYS', '21'))
TEAMS_WEBHOOK_URL = os.getenv('TEAMS_WEBHOOK_URL', '')
TEAMS_ALERT_EMAIL = os.getenv('TEAMS_ALERT_EMAIL', '')
TEAMS_ALERT_JOB_SECRET = os.getenv('TEAMS_ALERT_JOB_SECRET', '')
TEAMS_GRAPH_TENANT_ID = os.getenv('TEAMS_GRAPH_TENANT_ID', '')
TEAMS_GRAPH_CLIENT_ID = os.getenv('TEAMS_GRAPH_CLIENT_ID', '')
TEAMS_GRAPH_CLIENT_SECRET = os.getenv('TEAMS_GRAPH_CLIENT_SECRET', '')
TEAMS_GRAPH_TEAM_ID = os.getenv('TEAMS_GRAPH_TEAM_ID', '')
TEAMS_GRAPH_CHANNEL_ID = os.getenv('TEAMS_GRAPH_CHANNEL_ID', '')
# Mailbox that posts into Teams (pitstopbot@missionhiringhall.org).
TEAMS_BOT_UPN = os.getenv('TEAMS_BOT_UPN', '')

# Admin base URL for email links
ADMIN_BASE_URL = os.getenv('ADMIN_BASE_URL', 'https://mhh-client-backend-cuambzgeg3dfbphd.centralus-01.azurewebsites.net')
STAFF_APP_BASE_URL = os.getenv(
    'STAFF_APP_BASE_URL',
    'https://blue-glacier-0c5f06410.3.azurestaticapps.net/staff',
)
PUBLIC_APP_BASE_URL = os.getenv(
    'PUBLIC_APP_BASE_URL',
    'https://blue-glacier-0c5f06410.3.azurestaticapps.net',
)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {name} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': os.getenv('LOG_LEVEL', 'INFO'),
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        'config.admin_errors': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

# REST Framework settings
REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_AUTHENTICATION_CLASSES': (
        ['rest_framework.authentication.SessionAuthentication']
        + (
            ['rest_framework.authentication.BasicAuthentication']
            if os.getenv('ENABLE_BASIC_AUTH', 'true').lower() == 'true'
            else []
        )
    ),
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticatedOrReadOnly',
    ],
    'DEFAULT_THROTTLE_RATES': {
        # Public endpoints only (applied via explicit throttle classes)
        'public_client_create': os.getenv('THROTTLE_PUBLIC_CLIENT_CREATE', '20/hour'),
        'public_upcoming_classes': os.getenv('THROTTLE_PUBLIC_UPCOMING_CLASSES', '60/hour'),
        'kiosk_lookup': os.getenv('THROTTLE_KIOSK_LOOKUP', '120/hour'),
        'kiosk_submit': os.getenv('THROTTLE_KIOSK_SUBMIT', '40/hour'),
        'kiosk_upload': os.getenv('THROTTLE_KIOSK_UPLOAD', '30/hour'),
        'upload_invite': os.getenv('THROTTLE_UPLOAD_INVITE', '40/hour'),
        'worker_punch': os.getenv('THROTTLE_WORKER_PUNCH', '10/min'),
        'sms_inbound': os.getenv('THROTTLE_SMS_INBOUND', '120/hour'),
        'internal_job': os.getenv('THROTTLE_INTERNAL_JOB', '30/hour'),
    },
}

# Admin site customization moved to users.apps.UsersConfig.ready() to avoid AppRegistryNotReady
