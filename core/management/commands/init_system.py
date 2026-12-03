import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from core.structure import ensure_ouargla_structure


class Command(BaseCommand):
    help = (
        'Initialize Qatra institutional data and create the initial administrator. '
        'The password must come from ADMIN_INITIAL_PASSWORD and is never hard-coded.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--username', default=os.getenv('ADMIN_INITIAL_USERNAME', 'admin'), help='Superuser username')
        parser.add_argument('--email', default=os.getenv('ADMIN_INITIAL_EMAIL', 'admin@uniblood.dz'), help='Superuser email')
        parser.add_argument('--reset-password', action='store_true', help='Reset password if administrator account already exists')

    def handle(self, *args, **options):
        univ = ensure_ouargla_structure()

        self.stdout.write(self.style.SUCCESS(
            f'Institutional structure ready: {univ.name} with 4 campuses and 10 faculties.'
        ))

        username = options['username']
        password = os.getenv('ADMIN_INITIAL_PASSWORD', '')
        email = options['email']

        admin_user = User.objects.filter(username=username).first()
        if options.get('reset_password') and not password:
            raise CommandError(
                'ADMIN_INITIAL_PASSWORD is not set. Refusing to reset the administrator password to an empty value.'
            )
        if not admin_user:
            if not password:
                raise CommandError(
                    'ADMIN_INITIAL_PASSWORD is not set. Refusing to create an administrator without a password.'
                )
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

        self.stdout.write(self.style.SUCCESS('Qatra System Initialization Complete!'))
