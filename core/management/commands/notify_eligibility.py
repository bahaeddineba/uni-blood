from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import DonorProfile, Notice


class Command(BaseCommand):
    help = 'Create idempotent in-app notices for approved donors whose configured recovery dates have elapsed.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Report notices without creating them.')

    def handle(self, *args, **options):
        today = timezone.localdate()
        created = 0
        already_present = 0

        profiles = DonorProfile.objects.filter(
            verification_status=DonorProfile.STATUS_APPROVED
        ).select_related('user').iterator()

        for donor in profiles:
            due_tracks = []
            if donor.last_donation_date and donor.next_eligibility_date and donor.next_eligibility_date <= today:
                due_tracks.append((
                    f'اكتملت فترة الراحة البيولوجية | الدم | {donor.next_eligibility_date.isoformat()}',
                    'اكتملت فترة الأهلية المسجلة في ملفك. تحقق من حالة الأهلية الحالية في حسابك؛'
                    ' ويظل الفحص السريري مطلوباً قبل التبرع.',
                ))

            if (
                (donor.last_platelets_date or donor.last_donation_date)
                and donor.next_platelets_eligibility_date
                and donor.next_platelets_eligibility_date <= today
            ):
                due_tracks.append((
                    f'اكتملت فترة الأهلية للصفائح | {donor.next_platelets_eligibility_date.isoformat()}',
                    'انقضت فترة الأهلية المحددة في النظام للصفائح. تحقق من حالة الأهلية الحالية في حسابك؛'
                    ' ويظل الفحص السريري مطلوباً قبل التبرع.',
                ))

            for title, body in due_tracks:
                if options['dry_run']:
                    self.stdout.write(f'Would notify {donor.user.username}: {title}')
                    continue
                _, was_created = Notice.objects.get_or_create(
                    user=donor.user,
                    title=title,
                    defaults={'body': body},
                )
                if was_created:
                    created += 1
                else:
                    already_present += 1

        if options['dry_run']:
            self.stdout.write(self.style.SUCCESS('Dry run complete; no notices were created.'))
        else:
            self.stdout.write(self.style.SUCCESS(
                f'Eligibility notices created: {created}; already present: {already_present}.'
            ))
