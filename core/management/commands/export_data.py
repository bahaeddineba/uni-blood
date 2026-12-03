import csv
import io
from datetime import datetime

from django.contrib.auth.models import User
from django.core import serializers
from django.core.management.base import BaseCommand
from django.db.models import Count
from core.models import University, Campus, Faculty, DonorProfile, Donation, Notice


class Command(BaseCommand):
    help = 'Export full database as JSON (loaddata-compatible) or CSV for backup / local sync.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--format', choices=['json', 'csv'], default='json',
            help='Export format: json (complete loaddata backup) or csv (all donors spreadsheet).',
        )
        parser.add_argument(
            '--output', '-o', default='',
            help='Output file path. Defaults to uniblood_backup_<timestamp>.<ext>',
        )

    def handle(self, *args, **options):
        fmt = options['format']
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output = options['output'] or f'uniblood_backup_{timestamp}.{fmt}'

        if fmt == 'json':
            self._export_json(output)
        else:
            self._export_csv(output)

    def _export_json(self, output):
        """Full database dump as JSON (restorable via `python manage.py loaddata`)."""
        models = [User, University, Campus, Faculty, DonorProfile, Donation, Notice]
        all_objects = []
        for model in models:
            all_objects.extend(model.objects.all())

        data = serializers.serialize('json', all_objects, indent=2)
        # Strip password hashes and login timestamps from user records before writing.
        import json as _json
        records = _json.loads(data)
        for rec in records:
            if rec.get('model') == 'auth.user':
                for secret in ('password', 'last_login'):
                    rec['fields'].pop(secret, None)
        data = _json.dumps(records, ensure_ascii=False, indent=2)
        with open(output, 'w', encoding='utf-8') as f:
            f.write(data)

        counts = {m.__name__: m.objects.count() for m in models}
        self.stdout.write(self.style.SUCCESS(f'\nFull JSON backup saved to: {output}'))
        self.stdout.write('   Records exported:')
        for name, count in counts.items():
            self.stdout.write(f'      - {name}: {count}')
        self.stdout.write(f'   File size: {len(data):,} bytes\n')

    def _export_csv(self, output):
        """All registered donors spreadsheet with complete details."""
        donors = DonorProfile.objects.select_related(
            'user', 'university', 'campus', 'faculty'
        ).annotate(_donation_count=Count('donations', distinct=True))

        fieldnames = [
            'registration_number', 'username', 'full_name', 'email', 'phone',
            'blood_group', 'university', 'campus', 'faculty',
            'verification_status', 'donation_count', 'milestone_tier',
            'last_donation_date', 'last_platelets_date',
            'is_available_blood', 'is_available_platelets',
            'contact_consent', 'date_registered',
        ]

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()

        for d in donors:
            ms = d.milestone
            writer.writerow({
                'registration_number': d.registration_number,
                'username': d.user.username if d.user else '',
                'full_name': (d.user.get_full_name() or d.user.username) if d.user else '',
                'email': d.user.email if d.user else '',
                'phone': d.phone,
                'blood_group': d.blood_group,
                'university': d.university.name if d.university else '',
                'campus': d.campus.name if d.campus else '',
                'faculty': d.faculty.name if d.faculty else '',
                'verification_status': d.get_verification_status_display(),
                'donation_count': d._donation_count,
                'milestone_tier': ms.get('name', ''),
                'last_donation_date': d.last_donation_date or '',
                'last_platelets_date': d.last_platelets_date or '',
                'is_available_blood': d.is_available,
                'is_available_platelets': d.is_available_platelets,
                'contact_consent': d.contact_consent,
                'date_registered': d.created_at.strftime('%Y-%m-%d %H:%M') if d.created_at else '',
            })

        with open(output, 'w', encoding='utf-8-sig', newline='') as f:
            f.write(buf.getvalue())

        self.stdout.write(self.style.SUCCESS(f'\nCSV export saved to: {output}'))
        self.stdout.write(f'   Donors exported: {donors.count()}')
        self.stdout.write(f'   Columns: {len(fieldnames)}\n')
