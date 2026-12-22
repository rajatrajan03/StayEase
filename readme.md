<div align="center">

<img src="StayEase/static/img/logo/stayease-icon-192.png" alt="StayEase logo" width="96">

# StayEase

**Find a room that feels like home.**

A rental platform for PGs, hostels and rooms. Owners manage buildings, rooms, tenants and rent. Tenants search, book and pay with receipts.

[**Live site: stayease.site**](https://www.stayease.site)

![StayEase home page](docs/screenshots/home.jpg)

</div>

## What it does

| For tenants | For owners |
|---|---|
| Search by city, area, budget, room type and food | List buildings, add one room or a whole floor at once |
| Shortlist stays | Approve or decline booking requests |
| Three-step booking request | See live occupancy and monthly reports |
| ID verification after approval | Tenant directory with rent status |
| Record rent and download PDF receipts | Confirm rent payments |
| Raise maintenance issues | Track and resolve maintenance issues |
| Give move-out notice | Send notices to a building, close a stay |

Both sides get live in-app notifications and email updates.

## Screenshots

### Owner dashboard
![Owner dashboard](docs/screenshots/owner-dashboard.jpg)

### Browse rooms
![Browse rooms](docs/screenshots/tenant-browse.jpg)

| Rent and receipts | Reports |
|---|---|
| ![Rent and receipts](docs/screenshots/tenant-rent.jpg) | ![Owner reports](docs/screenshots/owner-reports.jpg) |

| Booking requests | Log in |
|---|---|
| ![Booking requests](docs/screenshots/owner-bookings.jpg) | ![Log in](docs/screenshots/login.jpg) |

<div align="center">

### On a phone

<img src="docs/screenshots/mobile-tenant.jpg" alt="Tenant dashboard on a phone" width="300">

</div>

## Tech stack

- **Backend:** Python, Django
- **Database:** PostgreSQL on Supabase (SQLite for local development)
- **Frontend:** Django templates, hand-written CSS and vanilla JavaScript
- **Email:** SMTP with branded HTML templates
- **PDFs:** ReportLab
- **Hosting:** Vercel

## How it is built

```
StayEase/
  accounts/     sign up, log in, password reset, profiles, identity, emails
  properties/   buildings, rooms, search, shortlist, notices
  bookings/     requests, approvals, rent, maintenance, move-out, reports
  payments/     listing payment records
  templates/    server-rendered pages
  static/       CSS, JavaScript, favicon
api/index.py    Vercel entry point
```

## Security

- ID numbers are validated and encrypted at rest
- An owner sees a tenant's phone number and ID only after approving their booking
- Role checks on every owner page, ownership checks on every record
- Sign-in locks after repeated wrong passwords
- CSRF protection, HTTPS-only cookies and HSTS in production
- Password reset links expire after one hour and work once

## Run it locally

You need Python 3.12 or newer.

```bash
git clone https://github.com/rajatrajan03/StayEase.git
cd StayEase
python -m venv venv
venv\Scripts\activate          # macOS or Linux: source venv/bin/activate
pip install -r requirements.txt

cd StayEase
python manage.py migrate
python manage.py shell -c "from accounts.demo import seed; seed()"
python manage.py runserver
```

Open http://127.0.0.1:8000. When running locally, the login page has one-click owner and tenant demo accounts with sample data. They are switched off on the live site.

### Environment variables

Nothing is required for local development. In production:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string |
| `SECRET_KEY` | Django secret key |
| `ID_ENCRYPTION_KEY` | Key used to encrypt ID numbers. Set once and keep it stable |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | Outgoing email |

## Author

Built by [Rajat Rajan](https://github.com/rajatrajan03).

### Listing photos

Run `python manage.py listing_photos` from the directory containing `manage.py` to generate missing WebP sizes for existing local JPG and PNG listings. The repository includes derivatives for the sample photos. New property and room photos generate derivatives on model save. Keep the original images. New uploads require writable persistent media storage.

### Optional SMS verification

Run migrations before using the account settings page. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_VERIFY_SERVICE_SID` in the server environment to enable Twilio Verify for Indian mobile numbers. Keep credentials out of source control. Enable India delivery and fraud controls in Twilio and review SMS costs before enabling live traffic.

Signed-in users can request a code under Settings after saving their phone number. Changing the number clears verification. Signup remains available without SMS. The app allows at most five sends per account per UTC day, at least 60 seconds apart, and five attempts per challenge within ten minutes. The tests mock the provider.
