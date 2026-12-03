import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from core.structure import ensure_ouargla_structure
class Command(BaseCommand):
    help='Create starter university structure and a demo administrator. Password comes from DEMO_ADMIN_PASSWORD (never hard-coded).'
    def handle(self,*args,**kwargs):
        demo_password=os.getenv('DEMO_ADMIN_PASSWORD','')
        if not User.objects.filter(username='admin').exists() and not demo_password:
            raise CommandError('DEMO_ADMIN_PASSWORD is not set. Refusing to create the demo administrator without a password.')
        ensure_ouargla_structure()
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser('admin','admin@example.com',demo_password)
            self.stdout.write(self.style.SUCCESS('Demo administrator "admin" created with the password from DEMO_ADMIN_PASSWORD.'))
        self.stdout.write(self.style.SUCCESS('Starter data created.'))
