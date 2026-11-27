from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import University,Campus,Faculty
class Command(BaseCommand):
    help='Create starter university structure and a demo administrator.'
    def handle(self,*args,**kwargs):
        u,_=University.objects.get_or_create(name='جامعة قاصدي مرباح ورقلة')
        c,_=Campus.objects.get_or_create(university=u,name='القطب الجامعي الرئيسي')
        for name in ['كلية التكنولوجيا','كلية الرياضيات وعلوم المادة','كلية العلوم التطبيقية','كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون','كلية العلوم الاقتصادية والتجارية وعلوم التسيير']:
            Faculty.objects.get_or_create(campus=c,name=name)
        if not User.objects.filter(username='admin').exists(): User.objects.create_superuser('admin','admin@example.com','ChangeMe123!')
        self.stdout.write(self.style.SUCCESS('Starter data created. Admin: admin / ChangeMe123! (change immediately).'))
