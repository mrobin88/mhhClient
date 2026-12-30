# Client barcodes

Every client has one barcode. Scanning it at the front door checks them in.

1. A barcode is made when a client is added. The first migration run makes one for everyone already in the system.
2. Staff see it on the client's page in the staff app, in the **ID card** box.
3. At `/checkin`, a scan shows "Welcome" with their first name and saves a visit note, the same as the phone check-in. The screen is ready for the next person after 5 seconds.

- The code is `MHH` plus 12 random digits, printed as Code 128. It is not the client's database number, and it holds nothing about them.
- The check-in page expects a USB or Bluetooth scanner that acts like a keyboard and presses Enter after each scan, which is the usual factory setting. To use a laptop's camera instead, open `/checkin/?camera` in Chrome on a Mac.
- No scanner, or a scratched card? Type or paste the code into the phone number box and press Continue. The 12 digits work without the `MHH`.
- Scanning twice within 10 minutes counts as one visit.
- The check-in page has no login, so a scan only ever returns a first name. The card link does show a full name, so staff should send it only to the client.

## The text that asks why they came in

After a scan, the client gets a text asking what they are here for. Their first reply within 4 hours is added to that visit note, and every reply is in **Messages**.

Once their answer is saved, they get one more text: "You're in line, and staff will be with you soon." It links to the job seekers page on the MHH website. There is no real queue behind this: it does not know anyone's place in line.

- It is off until `SMS_CHECKIN_REASON_ENABLED=true` is set on the server. It also needs the Azure texting settings, and the inbound SMS webhook for replies.
- One text per visit. People with texts turned off on their client page do not get it.
- The phone number check-in does not send it, because it already asks on the screen.

## Visit counts

Each day a client checks in, by scan or by phone number, is saved in its own small table (`ClientVisit`): the client and the date, nothing else. Why they came in stays in the case note, which only staff can read.

- Clients see their total and the last 6 months on their card page. Staff see the same in the **Visits** box on the client's page.
- Checking in twice in one day is one visit. Class attendance and staff-written notes are not counted.
- The first migration run counts past check-ins, using only who and when from the old check-in notes.
- **My card** at `/profiles/` shows the same counts, behind the client's phone number and PIN.
- The card link has no login, so it shows monthly counts and never exact dates.

## The card on a client's phone

Staff press **Text it**, **Email it** or **Copy link** in the ID card box. The link opens `/card/`, which shows the client's ID card (full name, Client ID, barcode). Phone screens need a "2D" or "imager" scanner; basic laser ones often cannot read them.

The page also shows wallet buttons once these are set on the server:

- **Apple Wallet:** an Apple Developer account (nonprofits can ask Apple to waive the fee) with a Pass Type ID and its certificate. Set `APPLE_WALLET_PASS_TYPE_ID`, `APPLE_WALLET_TEAM_ID`, `APPLE_WALLET_P12_BASE64` (the exported .p12 file as base64) and `APPLE_WALLET_P12_PASSWORD`. The certificate expires and has to be renewed.
- **Google Wallet:** a Google Wallet issuer account and a service account allowed to use it. Set `GOOGLE_WALLET_ISSUER_ID` and `GOOGLE_WALLET_KEY_BASE64` (the JSON key file as base64). Cards say "[TEST ONLY]" until Google approves the account.

Before launch, swap the plain buttons for Apple's and Google's official button images, which their rules ask for. `wallet_files/AppleWWDRCAG4.cer` is Apple's public certificate and lasts until December 2030.

**Print card** prints at real card size, 3.375 x 2.125 inches. The design is `frontend/src/shared/ClientCard.vue`.

The photo is a gray placeholder because the system does not store client photos. Do not use the Government ID scan: it shows an address, birth date and license number, and anyone with the card link would see it.

Not built yet: client photos, and replacing a lost card's code.
