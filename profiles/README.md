# Work profiles and employers

Clients build a work profile (photo, about, hours, experience, education, skills, languages, resume), employers MHH has approved can find them, and staff see every contact.

| Who | Where | Signs in with |
| --- | --- | --- |
| Client | `/profiles/` | Phone number and their MHH PIN |
| Employer | `/profiles/`, the same sign-in page, then their own site | Email and password, after an admin approves them and marks the fee paid |
| Staff | Staff app: **Jobs and employers**, and **Verified certificates** and **Hiring activity** on each client page | Their usual staff login |

## Rules the server enforces

- Employers see a first name, last initial and the profile. Full name, phone and email appear only after the client applies or presses **Share**.
- Nobody is listed until they agree. A listing ends after 3 weeks unless they say they are still looking.
- "Verified by MHH" means a staff member checked the certificate. Uploads and class attendance are shown to staff as evidence, but never count by themselves. Expired ones are hidden.
- Staff can attach the certificate itself when they verify it, or use one already in Documents. The client can download it under **My certificates**. Employers see only the name, who issued it and the date, never the file, because certificates can show a home address or license number.
- Employers are not Django users, so they can never sign in to anything meant for staff. Keep it that way.
- An employer sees only their own applicants and messages. **Hiring activity**, which lists every employer a client dealt with, is for staff only.
- Turning off an employer's access works right away and hides their jobs.
- Resumes are private until the client turns on sharing, and are never on the public link. Uploading one replaces the resume on their MHH client record.
- Photos are shrunk to a small square and saved again, which drops the location phones hide in them.
- Hours are a start and end for each day. An end at or before the start means the next day. The matching for employers is in `frontend/src/profiles/hours.ts`.
- A new profile starts with suggestions from the client's MHH record: a finished program, jobs MHH placed them in, and their language. They uncheck what they don't want before anything is saved. What may be suggested is in `from_record.py`.
- A job post saves its pay, area, days and hours in separate boxes so clients can filter by them. `Job.hourly` turns yearly pay into hourly. The list of areas is `Job.AREAS`.
- Employers search people, and clients search jobs, in plain words, including days, times and pay. It is in `frontend/src/profiles/search.ts`.
- Proof of employment is added to the client's Documents. It never replaces proof from an earlier job.

## The MHH PIN

- Staff make the first one on the client's page and it is shown once. It is a random 6-digit number, and it works here and in Career Climb.
- A client who forgets it presses **Forgot your PIN?**, gets a code by text, and sees a new PIN on the screen. The old one stops working and they are signed out everywhere else.
- 5 wrong PINs lock sign-in for 15 minutes. 20 wrong in a row turn the PIN off until the client resets it by text or staff make a new one. On a shared phone, a wrong PIN counts against everyone on that number.
- Sign-in gives the same answer for a wrong PIN, a locked one and a number MHH does not know, so it cannot be used to look up who is a client. Employer sign-in works the same way.
- A code works once, for 10 minutes and 5 tries. Someone can get 5 codes a day, a minute apart. People on a shared phone each get their own code with their name on it.
- It needs the Azure texting settings. Without them, or if the client turned off texts, staff make the new PIN.
- Whoever has the phone can reset the PIN, so staff should update a client's phone number when it changes.

## The ID card

**My card** shows the client their MHH ID card. The back has a QR code and link to their work profile, which only opens while they are open to work. Staff print both sides from the **ID card** box, and the wallet cards carry the same link.

The Apple and Google Wallet buttons turn on when their settings are filled in (see `barcodes/README.md`). Until then, a labeled preview shows when `DEBUG=true`, and nothing shows on the live site.

It also shows **My visits**: their total check-ins and a count for each of the last 6 months. Employers never see this. The counts come from `barcodes/visits.py`, not case notes.

## Messages

Clients and employers can write back and forth under each contact, before any phone number is shared. Staff can read every conversation, and both sides are told so. Either side can end one for good. After 5 messages with no answer, the sender has to wait. An open conversation checks for new messages every 5 seconds, but neither side gets a text or email yet.

## Employment verification form (OEWD)

1. The client applies or shares their details, and the employer presses **I hired them** under Contacts.
2. The employer fills in the employment questions and signs. The client's name, company name and job title are already known, and the address is remembered from their last form. The contact's status becomes **Hired**.
3. Staff open the form under **Jobs and employers**, read it and sign for MHH.
4. The finished PDF is saved in the client's Documents, ready to send to OEWD. It cannot be edited after that.
5. Staff check the job, pay and start date, choose full-time, part-time or contract, and press **Add to placements**. That creates the `JobPlacement` the reports count.

The education and diploma sections are left blank. The blank form is `forms/oewd-employment-verification-06-26.pdf`. When OEWD puts out a new version, replace it and check the positions in `hire_forms.py`, because answers are placed by position.

Ask OEWD whether they accept signatures made on a screen before relying on this.

## Emails to MHH

These go to `EMPLOYER_ALERT_EMAIL`, which is `info@missionhiringhall.org` unless the server says otherwise. Replying writes to the employer.

- A company asks for access
- An admin approves a company, so the access fee is due
- An admin marks the fee as paid
- An employer asks for a spotlight event or job fair

They use the site's existing email settings. If email is not set up, as on a laptop, nothing is sent and the site works as usual.

## Try it on your computer

1. Set up the project as the main README says, then run `python manage.py migrate`. Use `DEBUG=true`.
2. Start it with `./start-dev.sh` and open `/profiles/`.
3. In the staff app, open a client and make a PIN in the **MHH PIN and Career Climb** box. Sign in at `/profiles/` with their phone number and PIN.
4. For an employer, press **Ask for access** at `/profiles/`. Then, as an admin, approve them and mark the fee as paid under **Jobs and employers**.

Run the tests with `python manage.py test profiles`.

## Going live

- Merging to `main` deploys right away. It adds the tables for this app and changes no existing ones.
- One new Python package, `pypdf`, and one new frontend package, `qrcode-generator`.
- Set `EMPLOYER_ALERT_EMAIL` if the emails should go somewhere else.

## Not built

- Alerts to clients and employers: the 3-week reminder, new messages, applications and approvals only show on screen.
- Taking payment: an admin marks the fee as paid.
- Recording a placement for a hire that has no signed form.

Get a security review before real clients or employers use this.
