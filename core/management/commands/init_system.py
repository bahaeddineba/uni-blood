from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import University, Campus, Faculty

class Command(BaseCommand):
    help = 'Initialize UNI BLOOD institutional data and create default production administrator.'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='admin', help='Superuser username')
        parser.add_argument('--password', default='AdminPassword2026!', help='Superuser password')
        parser.add_argument('--email', default='admin@uniblood.dz', help='Superuser email')

    def handle(self, *args, **options):
        # 1. Seed University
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

        created_c = 0
        created_f = 0
        for campus_name, faculties in campuses_data.items():
            campus, c_created = Campus.objects.get_or_create(university=univ, name=campus_name)
            if c_created:
                created_c += 1
            for fac_name in faculties:
                _, f_created = Faculty.objects.get_or_create(campus=campus, name=fac_name)
                if f_created:
                    created_f += 1

        self.stdout.write(self.style.SUCCESS(
            f'Institutional structure ready: {University.objects.count()} University, '
            f'{Campus.objects.count()} Campuses, {Faculty.objects.count()} Faculties.'
        ))

        # 2. Seed / Update Superuser
        username = options['username']
        password = options['password']
        email = options['email']

        admin_user = User.objects.filter(username=username).first()
        if not admin_user:
            admin_user = User.objects.create_superuser(username=username, email=email, password=password)
            self.stdout.write(self.style.SUCCESS(
                f'Administrator account created: username: {username} | password: {password}'
            ))
        else:
            admin_user.is_staff = True
            admin_user.is_superuser = True
            admin_user.set_password(password)
            admin_user.save()
            self.stdout.write(self.style.SUCCESS(
                f'Existing administrator {username} updated with specified password.'
            ))

        self.stdout.write(self.style.SUCCESS('🎉 UNI BLOOD System Initialization Complete!'))
