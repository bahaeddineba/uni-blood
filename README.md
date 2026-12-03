# Qatra — University Blood Donation Platform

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

Demo administrator created by `seed_demo` (set `DEMO_ADMIN_PASSWORD` in `.env` first; the command refuses to run without it):
- Username: `admin`
- Password: the value of `DEMO_ADMIN_PASSWORD`

Production administrator created by `init_system` (set `ADMIN_INITIAL_PASSWORD` in the environment; the command refuses to create an account without it).

**Change the administrator password immediately** after first login. Admin dashboard is available at `/admin-panel/`; Django admin is at `/django-admin/`.

## University structure
Qatra is configured for Kasdi Merbah University — Ouargla. The active registration structure is:
- Campus 1: Mathematics and Material Sciences; Medicine.
- Campus 2: Economics, Commercial and Management Sciences; Law and Political Science; Letters and Languages; Humanities and Social Sciences.
- Campus 3: New Information and Communication Technologies; Applied Sciences; Hydrocarbons, Renewable Energies and Earth and Universe Sciences.
- Campus 4: Natural and Life Sciences.

Run migrations to apply the structure. `seed_demo` ensures this canonical structure and creates the demo administrator; legacy academic records remain archived for historical donor profiles and are excluded from new registration choices. Registration validates that the chosen faculty belongs to the selected campus and university.

## PostgreSQL
Set the `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` values in `.env`. If `DB_NAME` is unset, SQLite is used. Install the requirements and run migrations.

## Eligibility configuration
Set `DONATION_ELIGIBILITY_INTERVAL_MONTHS=3` in `.env`. The initial value is a configurable product rule, not a medical determination. Eligibility varies by donation type, donor circumstances, and local health guidance. A date becoming eligible only means the configured waiting interval elapsed; medical screening and clearance must be handled by qualified healthcare personnel before donation.

Set `PLATELETS_ELIGIBILITY_INTERVAL_DAYS=30` for the interval after a platelet donation. The separate `BLOOD_TO_PLATELETS_ELIGIBILITY_INTERVAL_DAYS` setting controls the institution-approved interval before platelet donation after whole blood; it defaults to the platelet interval. These are configurable product rules and must be approved by the institution's healthcare authority.

The next eligibility date is stored when a donation is confirmed. The donor's `is_available` property checks the current local date against that date at request time, so availability naturally returns when the date arrives without a browser timer. The scheduled command below is only needed to create the optional in-app notice.

If an administrator account was previously created with an older deployment's default password, rotate it with `ADMIN_INITIAL_PASSWORD` set and run `python manage.py init_system --reset-password` once.

To create in-app notices when recovery dates elapse, schedule `python manage.py notify_eligibility` to run daily. The command is safe to rerun and supports `--dry-run` to preview notices.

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
This is a functional starter implementation, not a certified medical system. It intentionally does not make medical eligibility decisions, expose donor phone numbers in the public directory, send SMS, or provide emergency dispatch. New accounts can sign in immediately and remain pending until approved by a university administrator. Outbound email delivery and email confirmation are currently disabled.

## Email and local setup
- Email remains a required contact field and accepts Gmail addresses and other valid email addresses; it is not verified during registration.
- Phone numbers are normalized to ten digits and must start with `05`, `06`, or `07`.
- Password reset messages are stored locally in `sent_emails/` during development. Live email delivery is not configured.
- Apply database updates with `python manage.py migrate` after pulling changes.

## Tests
Run:
```powershell
python manage.py check
python manage.py test
```
