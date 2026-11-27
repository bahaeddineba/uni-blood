from django.db import migrations

def seed_university_data(apps, schema_editor):
    University = apps.get_model('core', 'University')
    Campus = apps.get_model('core', 'Campus')
    Faculty = apps.get_model('core', 'Faculty')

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

def unseed_university_data(apps, schema_editor):
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_add_platelets_donation'),
    ]

    operations = [
        migrations.RunPython(seed_university_data, reverse_code=unseed_university_data),
    ]
