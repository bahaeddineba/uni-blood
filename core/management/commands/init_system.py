import os
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import University, Campus, Faculty


class Command(BaseCommand):
    help = 'Initialize UNI BLOOD institutional data and create initial production administrator.'

    def add_arguments(self, parser):
        parser.add_argument('--username', default=os.getenv('ADMIN_INITIAL_USERNAME', 'admin'), help='Superuser username')
        parser.add_argument('--password', default=os.getenv('ADMIN_INITIAL_PASSWORD', 'AdminPassword2026!'), help='Initial superuser password')
        parser.add_argument('--email', default=os.getenv('ADMIN_INITIAL_EMAIL', 'admin@uniblood.dz'), help='Superuser email')
        parser.add_argument('--reset-password', action='store_true', help='Reset password if administrator account already exists')

    def handle(self, *args, **options):
        univ, _ = University.objects.get_or_create(name='جامعة قاصدي مرباح - ورقلة')

        campuses_data = {
            'القطب الجامعي 01': [
                'كلية الرياضيات وعلوم المادة',
                'كلية علوم الطبيعة والحياة',
            ],
            'القطب الجامعي 02': [
                'كلية العلوم الاقتصادية والتجارية وعلوم التسيير',
                'كلية العلوم الإنسانية والاجتماعية',
            ],
            'القطب الجامعي 03': [
                'كلية التكنولوجيات الحديثة للمعلومات والاتصال (NTIC)',
                'كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون',
                'كلية العلوم التطبيقية',
                'معهد التكنولوجيا التطبيقية (IUT)',
                'معهد علوم وتقنيات النشاطات البدنية والرياضية (STAPS)',
            ],
            'قطب وسط المدينة / ملحقة الطب': [
                'ملحقة كلية الطب والصيدلة (Faculté de Médecine)',
                'كلية الحقوق والعلوم السياسية',
                'كلية الآداب واللغات',
            ],
        }

        for campus_name, faculties in campuses_data.items():
            campus, _ = Campus.objects.get_or_create(university=univ, name=campus_name)
            for fac_name in faculties:
                Faculty.objects.get_or_create(campus=campus, name=fac_name)

        self.stdout.write(self.style.SUCCESS(
            f'Institutional structure ready: {University.objects.count()} University, '
            f'{Campus.objects.count()} Campuses, {Faculty.objects.count()} Faculties.'
        ))

        username = options['username']
        password = options['password']
        email = options['email']

        admin_user = User.objects.filter(username=username).first()
        if not admin_user:
            User.objects.create_superuser(username=username, email=email, password=password)
            self.stdout.write(self.style.SUCCESS(f'Administrator account created: {username}'))
        else:
            changed = False
            if not admin_user.is_staff or not admin_user.is_superuser:
                admin_user.is_staff = True
                admin_user.is_superuser = True
                changed = True
            if options.get('reset_password'):
                admin_user.set_password(password)
                changed = True
            if changed:
                admin_user.save()
            self.stdout.write(self.style.SUCCESS(
                f'Administrator {username} already exists (preserved existing password).'
            ))

        self.stdout.write(self.style.SUCCESS('UNI BLOOD System Initialization Complete!'))
