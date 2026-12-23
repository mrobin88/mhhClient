# Client Services Management System

A production staff application that runs the daily operations of a San Francisco workforce development nonprofit.

**The problem it replaced:** client intake, case notes, class rosters, document collection, and the reporting funders require were spread across paper tally sheets, disconnected spreadsheets, and staff memory. Nobody could answer "how many clients did we place last quarter" without a week of manual assembly, and documents went missing between programs.

**What it does now:** one system of record covering intake through outcome, with the funder-facing reports generated from the same data staff enter during normal work.

**Built and operated by [Matthew Robin](https://github.com/mrobin88)** — Django REST backend, Vue 3 staff application, PostgreSQL, Azure hosting.

---

## Scope

| Area | What it covers |
| --- | --- |
| Client records | Intake, demographics, employment status, program enrollment, encrypted identity fields |
| Case management | Timestamped notes, follow-up tracking, staff assignment, activity feed |
| Classes | Templates, sessions, rosters, enrollment, calendar, automatic roster emails on change |
| Documents | Collection checklists, upload invites, Azure Blob storage, per-program requirements |
| SMS | Staff campaigns with admin approval, inbound reply webhook, class confirmations |
| Field operations | Public kiosk check-in, worker time punch, incident reports, daily feedback |
| Reporting | Impact, client outcomes, workforce inventory, manager operations, Pit Stop hours, missing-document audits |
| Access control | Staff session auth, role separation, administrator-only actions, audit logging |

---

## Architecture

```
frontend/
  src/staff/      Vue 3 + TypeScript staff application (54 components)
  src/checkin/    Public kiosk check-in
  src/worker/     Field worker app
clients/          Django app: models, API, reporting, SMS, kiosk, documents
users/            Auth and staff accounts
careerclimb/      Client-facing typing practice module
```

**Backend** — Django + Django REST Framework, 22 models across 59 migrations, 85 API routes, 196 tests.

**Frontend** — Vue 3, TypeScript, Vite, Tailwind, Chart.js, jsPDF.

**Infrastructure** — Azure Static Web Apps (frontend), Azure App Service (API), PostgreSQL, Azure Blob Storage, Azure Communication Services for SMS.

---

## Engineering notes

**Encrypted identity fields.** SSN and similar fields are encrypted at the application layer with versioned Fernet keys (`SSN_ACTIVE_KEY_ID`, `SSN_ENCRYPTION_KEYS`), so a database compromise alone does not expose them and keys can be rotated without a rewrite.

**Reporting that matches the paperwork.** Several funder reports have a required printed format. Those views render print-ready documents and CSV packages from live data instead of a staff member rebuilding a spreadsheet each cycle. Report packages are zipped bundles of the CSVs and PDFs for a reporting period.

**Outbound SMS is gated.** Staff compose a campaign, but an administrator must approve it before anything sends. Every recipient is recorded on a roster so inbound replies can be matched back to a person, and a recipient can be excluded from future sends.

**Public endpoints are throttled.** Kiosk lookup, kiosk submit, upload invites, and public client creation each have independent per-hour limits, because these are reachable without a staff session.

**Paper-compatible outputs.** The landscape sign-in sheet generates to match the roster staff already print, so adopting the system did not require changing a process the front desk depends on.

---

## Local setup

Requires Python 3.11+ and Node 20+.

```bash
cp env.example .env
python3 -m venv venv
venv/bin/pip install -r requirements.txt
npm --prefix frontend install
venv/bin/python manage.py migrate
venv/bin/python manage.py createsuperuser
./start-dev.sh
```

- Staff app: `http://localhost:5173/staff/`
- Django admin: `http://localhost:8000/admin/`
- Public frontend: `http://localhost:5173`

SQLite is used when `DATABASE_URL` is blank. `env.example` documents every integration switch; SMS, Teams alerts, and Azure storage are all off by default and stay inert without credentials.

## Tests

```bash
venv/bin/python manage.py test
```

196 backend tests cover client records, class scheduling and rosters, SMS campaigns and approval, reporting exports, kiosk endpoints, document checklists, and permission boundaries.
