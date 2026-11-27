# UNI BLOOD — University Blood Donation Platform

A Django-based university donor management starter with an intentionally polished Arabic-first responsive interface.

## Features included
- Public landing page with live database statistics.
- Donor registration and Django authentication.
- University / campus / faculty structure.
- Registration requests default to `PENDING` and require staff approval.
- Donor dashboard and profile summary.
- Staff administration dashboard and pending approval workflow.
- Donor directory with blood group, faculty and availability filters.
- Confirmed donation records update the donor's last donation and next eligibility date.
- Eligibility is computed from the configured interval (default 3 calendar months) and current local date; it does not depend on browser timers or a user opening the site.
- In-app notices for approval and confirmed donations.
- Django admin for maintaining university structures and records.
- Responsive Arabic RTL UI with a red / ivory / green design system.

## Requirements
- Python 3.10+
- pip
- SQLite for local quick start; PostgreSQL is supported for production.

## Windows quick start (PowerShell)
```powershell
cd path/ to/ uni_blood
py -m venv .venv
./.venv/Scripts/Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate --run-syncdb
python manage.py seed_demo
python manage.py runserver
```
Open http://127.0.0.1:8000/

Demo administrator created by `seed_demo`:
- Username: `admin`
- Password: `ChangeMe123!`

**Immediately change this password** after first login. Admin dashboard is available at `/admin-panel/`; Django admin is at `/django-admin/`.

## Add / maintain university data
The `seed_demo` command creates a starter university, a campus, and example faculties for demonstration. Edit them through `/django-admin/` or replace them with the institution's official structure. Registration form requires the selected campus to belong to the selected university and the faculty to belong to that campus.

## PostgreSQL
Set the `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` values in `.env`. If `DB_NAME` is unset, SQLite is used. Install the requirements and run migrations.

## Eligibility configuration
Set `DONATION_ELIGIBILITY_INTERVAL_MONTHS=3` in `.env`. The initial value is a configurable product rule, not a medical determination. Eligibility varies by donation type, donor circumstances, and local health guidance. A date becoming eligible only means the configured waiting interval elapsed; medical screening and clearance must be handled by qualified healthcare personnel before donation.

The next eligibility date is stored when a donation is confirmed. The donor's `is_available` property checks the current local date against that date at request time, so availability naturally returns when the date arrives without a browser timer or scheduled job.

## Important production checklist
Before real deployment:
- Replace `DJANGO_SECRET_KEY` with a long random secret.
- Set `DJANGO_DEBUG=False` and configure `DJANGO_ALLOWED_HOSTS`.
- Configure PostgreSQL, HTTPS, secure cookies, backups, monitoring and email delivery.
- Add institutional identity verification for university registration numbers.
- Review privacy, consent, retention and data access policies with the university and comply with applicable Algerian law.
- Configure staff roles and least-privilege permissions; the starter admin dashboard uses Django `is_staff` as its initial access gate.
- Add rate limiting, MFA for administrators, and a documented incident response process.
- Conduct security, accessibility and load testing before production.
- Have medical eligibility policies approved by the relevant healthcare authority.

## Known scope boundaries
This is a functional starter implementation, not a certified medical system. It intentionally does not make medical eligibility decisions, expose donor phone numbers in the public directory, send external SMS/email, or provide emergency dispatch. Those require institutional policy, consent, verified integrations and additional review.

## Tests
Run:
```powershell
python manage.py check
python manage.py test
```
