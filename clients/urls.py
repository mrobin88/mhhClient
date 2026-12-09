from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ClientViewSet,
    CaseNoteViewSet,
    DocumentDownloadView,
    ResumeDownloadView,
    client_dashboard_stats,
    PitStopApplicationViewSet,
)
from .reports import (
    ReportsHubView,
    ClientOutcomesReportCSVView,
    ClientOutcomesPackageView,
    ManagerOperationsPackageView,
    WorkforceInventoryPackageView,
    ClientFilePackageView,
    PitStopHoursReportCSVView,
    PitStopHoursPrintableView,
    PitStopHoursPackageView,
    CityBuildMissingDocsReportCSVView,
    ImpactReportCSVView,
)
from .worker_views import (
    worker_login,
    worker_logout,
    worker_profile,
    worker_profile_update,
    worker_work_sites,
    worker_time_punch,
    worker_incident_report,
    worker_daily_feedback,
    worker_dashboard_summary,
)
from .kiosk_views import KioskCheckInLookupView, KioskCheckInSubmitView, KioskDocumentUploadView
from .staff_views import (
    staff_csrf,
    staff_session,
    staff_login,
    staff_logout,
    staff_profile,
    staff_clients,
    staff_client_create,
    staff_client_detail,
    staff_client_notes,
    staff_client_communications,
    staff_client_pitstop_promote,
    staff_password_reset,
    staff_password_reset_confirm,
    staff_messages,
    staff_messages_unread_count,
    staff_text_campaigns,
    staff_text_campaign_detail,
    staff_text_campaign_send,
    staff_text_campaign_decline,
    staff_text_campaign_recipient,
)
from .dashboard_views import (
    dashboard_recent_clients,
    dashboard_new_pitstop_applications,
    dashboard_citybuild_interest,
    dashboard_program_distribution,
    dashboard_activity_feed,
    dashboard_usage_stats,
    dashboard_document_types,
    dashboard_document_upload,
)
from .ticket_views import (
    staff_tickets,
    staff_ticket_detail,
    staff_ticket_attachments,
    staff_ticket_assignees,
    staff_ticket_meta,
)
from .class_views import (
    public_upcoming_classes,
    staff_upcoming_classes,
    staff_class_review_email,
    staff_class_roster,
    staff_class_roster_csv,
    staff_class_roster_print,
    staff_class_enroll,
    staff_class_text_preview,
    staff_class_unenroll,
    staff_client_classes,
    staff_class_templates,
    staff_class_template_create,
    staff_class_template_update,
    staff_class_template_sessions,
    staff_class_template_generate_sessions,
    staff_class_session_create,
    staff_class_session_update,
    staff_class_enrollment_status,
)
from .sms_views import sms_inbound
from .job_views import stale_applicant_alerts_job
from .pitstop_staff_views import staff_pitstop_application_detail, staff_pitstop_applications
from .upload_invite_views import (
    PublicDocumentUploadInviteView,
    staff_client_upload_invites,
    staff_upload_invite_revoke,
)

router = DefaultRouter()
router.register(r'clients', ClientViewSet)
router.register(r'case-notes', CaseNoteViewSet)
router.register(r'pitstop-applications', PitStopApplicationViewSet, basename='pitstop-application')

urlpatterns = [
    path('', include(router.urls)),
    path('documents/<int:pk>/download/', DocumentDownloadView.as_view(), name='document-download'),
    path(
        'document-upload/<str:token>/',
        PublicDocumentUploadInviteView.as_view(),
        name='public-document-upload-invite',
    ),
    path('clients/<int:pk>/resume/', ResumeDownloadView.as_view(), name='client-resume-download'),
    path('dashboard/stats/', client_dashboard_stats, name='client-dashboard-stats'),
    
    # CSV Export Reports
    path('reports/', ReportsHubView.as_view(), name='reports-hub'),
    path('reports/impact.csv', ImpactReportCSVView.as_view(), name='impact-report-csv'),
    path('reports/client-outcomes/', ClientOutcomesReportCSVView.as_view(), name='client-outcomes-report-csv'),
    path('reports/client-outcomes-package/', ClientOutcomesPackageView.as_view(), name='client-outcomes-package'),
    path('reports/manager-operations-package/', ManagerOperationsPackageView.as_view(), name='manager-operations-package'),
    path('reports/workforce-inventory-package/', WorkforceInventoryPackageView.as_view(), name='workforce-inventory-package'),
    path('reports/client-file-package/', ClientFilePackageView.as_view(), name='client-file-package'),
    path('reports/pitstop-hours/', PitStopHoursReportCSVView.as_view(), name='pitstop-hours-report-csv'),
    path('reports/pitstop-hours/print/', PitStopHoursPrintableView.as_view(), name='pitstop-hours-printable'),
    path('reports/pitstop-hours-package/', PitStopHoursPackageView.as_view(), name='pitstop-hours-package'),
    path(
        'reports/citybuild-missing-docs/',
        CityBuildMissingDocsReportCSVView.as_view(),
        name='citybuild-missing-docs-report-csv',
    ),
    
    # Worker Portal API (open shifts + cover interest)
    path('worker/login/', worker_login, name='worker-login'),
    path('worker/logout/', worker_logout, name='worker-logout'),
    path('worker/profile/', worker_profile, name='worker-profile'),
    path('worker/profile/update/', worker_profile_update, name='worker-profile-update'),
    path('worker/work-sites/', worker_work_sites, name='worker-work-sites'),
    path('worker/time-punch/', worker_time_punch, name='worker-time-punch'),
    path('worker/incident-report/', worker_incident_report, name='worker-incident-report'),
    path('worker/daily-feedback/', worker_daily_feedback, name='worker-daily-feedback'),
    path('worker/dashboard-summary/', worker_dashboard_summary, name='worker-dashboard-summary'),
    # Lobby kiosk: self check-in case note (static web app -> API)
    path('kiosk/check-in/lookup/', KioskCheckInLookupView.as_view(), name='kiosk-check-in-lookup'),
    path('kiosk/check-in/submit/', KioskCheckInSubmitView.as_view(), name='kiosk-check-in-submit'),
    path('kiosk/check-in/upload-document/', KioskDocumentUploadView.as_view(), name='kiosk-check-in-upload-document'),
    path('classes/upcoming/', public_upcoming_classes, name='public-classes-upcoming'),
    path('sms/inbound/', sms_inbound, name='sms-inbound'),
    path(
        'jobs/stale-applicant-alerts/',
        stale_applicant_alerts_job,
        name='jobs-stale-applicant-alerts',
    ),

    # Staff SPA (Django session auth)
    path('staff/csrf/', staff_csrf, name='staff-csrf'),
    path('staff/session/', staff_session, name='staff-session'),
    path('staff/login/', staff_login, name='staff-login'),
    path('staff/logout/', staff_logout, name='staff-logout'),
    path('staff/profile/', staff_profile, name='staff-profile'),
    path('staff/clients/', staff_clients, name='staff-clients'),
    path('staff/clients/create/', staff_client_create, name='staff-client-create'),
    path(
        'staff/clients/<int:pk>/upload-invites/',
        staff_client_upload_invites,
        name='staff-client-upload-invites',
    ),
    path(
        'staff/upload-invites/<int:invite_id>/revoke/',
        staff_upload_invite_revoke,
        name='staff-upload-invite-revoke',
    ),
    path('staff/clients/<int:pk>/', staff_client_detail, name='staff-client-detail'),
    path('staff/clients/<int:pk>/notes/', staff_client_notes, name='staff-client-notes'),
    path(
        'staff/clients/<int:pk>/communications/',
        staff_client_communications,
        name='staff-client-communications',
    ),
    path(
        'staff/clients/<int:pk>/pitstop/promote/',
        staff_client_pitstop_promote,
        name='staff-client-pitstop-promote',
    ),
    path('staff/password-reset/', staff_password_reset, name='staff-password-reset'),
    path('staff/password-reset/confirm/', staff_password_reset_confirm, name='staff-password-reset-confirm'),
    path('staff/pitstop-applications/', staff_pitstop_applications, name='staff-pitstop-applications'),
    path(
        'staff/pitstop-applications/<int:pk>/',
        staff_pitstop_application_detail,
        name='staff-pitstop-application-detail',
    ),
    path('staff/messages/', staff_messages, name='staff-messages'),
    path('staff/messages/unread-count/', staff_messages_unread_count, name='staff-messages-unread-count'),
    path('staff/text-campaigns/', staff_text_campaigns, name='staff-text-campaigns'),
    path(
        'staff/text-campaigns/<int:pk>/',
        staff_text_campaign_detail,
        name='staff-text-campaign-detail',
    ),
    path(
        'staff/text-campaigns/<int:pk>/send/',
        staff_text_campaign_send,
        name='staff-text-campaign-send',
    ),
    path(
        'staff/text-campaigns/<int:pk>/decline/',
        staff_text_campaign_decline,
        name='staff-text-campaign-decline',
    ),
    path(
        'staff/text-campaigns/<int:pk>/recipients/<int:recipient_pk>/',
        staff_text_campaign_recipient,
        name='staff-text-campaign-recipient',
    ),

    # Staff Dashboard
    path('staff/dashboard/recent-clients/', dashboard_recent_clients, name='dashboard-recent-clients'),
    path(
        'staff/dashboard/new-pitstop-applications/',
        dashboard_new_pitstop_applications,
        name='dashboard-new-pitstop-applications',
    ),
    path(
        'staff/dashboard/citybuild-interest/',
        dashboard_citybuild_interest,
        name='dashboard-citybuild-interest',
    ),
    path('staff/dashboard/program-distribution/', dashboard_program_distribution, name='dashboard-program-distribution'),
    path('staff/dashboard/activity-feed/', dashboard_activity_feed, name='dashboard-activity-feed'),
    path('staff/dashboard/usage-stats/', dashboard_usage_stats, name='dashboard-usage-stats'),
    path('staff/dashboard/document-types/', dashboard_document_types, name='dashboard-document-types'),
    path('staff/dashboard/document-upload/', dashboard_document_upload, name='dashboard-document-upload'),
    path('staff/tickets/', staff_tickets, name='staff-tickets'),
    path('staff/tickets/meta/', staff_ticket_meta, name='staff-ticket-meta'),
    path('staff/tickets/assignees/', staff_ticket_assignees, name='staff-ticket-assignees'),
    path('staff/tickets/<int:pk>/', staff_ticket_detail, name='staff-ticket-detail'),
    path('staff/tickets/<int:pk>/attachments/', staff_ticket_attachments, name='staff-ticket-attachments'),

    # Classes & Trainings
    path('staff/classes/upcoming/', staff_upcoming_classes, name='staff-classes-upcoming'),
    path('staff/classes/review-email/', staff_class_review_email, name='staff-classes-review-email'),
    path('staff/classes/<int:session_id>/roster/', staff_class_roster, name='staff-classes-roster'),
    path(
        'staff/classes/<int:session_id>/roster.csv',
        staff_class_roster_csv,
        name='staff-classes-roster-csv',
    ),
    path(
        'staff/classes/<int:session_id>/roster/print/',
        staff_class_roster_print,
        name='staff-classes-roster-print',
    ),
    path('staff/classes/<int:session_id>/enroll/', staff_class_enroll, name='staff-classes-enroll'),
    path('staff/classes/<int:session_id>/unenroll/', staff_class_unenroll, name='staff-classes-unenroll'),
    path(
        'staff/classes/<int:session_id>/text-preview/',
        staff_class_text_preview,
        name='staff-classes-text-preview',
    ),
    path('staff/clients/<int:pk>/classes/', staff_client_classes, name='staff-client-classes'),

    # Staff-managed class templates (no admin needed for day-to-day scheduling)
    path('staff/classes/templates/', staff_class_templates, name='staff-class-templates'),
    path('staff/classes/templates/create/', staff_class_template_create, name='staff-class-template-create'),
    path(
        'staff/classes/templates/<int:template_id>/',
        staff_class_template_update,
        name='staff-class-template-update',
    ),
    path(
        'staff/classes/templates/<int:template_id>/sessions/',
        staff_class_template_sessions,
        name='staff-class-template-sessions',
    ),
    path(
        'staff/classes/templates/<int:template_id>/generate-sessions/',
        staff_class_template_generate_sessions,
        name='staff-class-template-generate-sessions',
    ),
    path('staff/classes/sessions/create/', staff_class_session_create, name='staff-class-session-create'),
    path(
        'staff/classes/sessions/<int:session_id>/',
        staff_class_session_update,
        name='staff-class-session-update',
    ),
    path(
        'staff/classes/enrollments/<int:enrollment_id>/status/',
        staff_class_enrollment_status,
        name='staff-class-enrollment-status',
    ),
]