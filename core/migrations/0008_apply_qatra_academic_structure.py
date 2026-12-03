from django.db import migrations


UNIVERSITY_NAME = 'جامعة قاصدي مرباح - ورقلة'
STRUCTURE = {
    'القطب الجامعي الأول': {
        'كلية الرياضيات وعلوم المادة': ['كلية الرياضيات وعلوم المادة'],
        'كلية الطب': ['كلية الطب', 'ملحقة كلية الطب والصيدلة (Faculté de Médecine)'],
    },
    'القطب الجامعي الثاني': {
        'كلية العلوم الاقتصادية والعلوم التجارية وعلوم التسيير': [
            'كلية العلوم الاقتصادية والتجارية وعلوم التسيير',
            'كلية العلوم الاقتصادية والعلوم التجارية وعلوم التسيير',
        ],
        'كلية الحقوق والعلوم السياسية': ['كلية الحقوق والعلوم السياسية'],
        'كلية الآداب واللغات': ['كلية الآداب واللغات'],
        'كلية العلوم الإنسانية والاجتماعية': ['كلية العلوم الإنسانية والاجتماعية'],
    },
    'القطب الجامعي الثالث': {
        'كلية التكنولوجيات الحديثة للمعلومات والاتصال': [
            'كلية التكنولوجيات الحديثة للمعلومات والاتصال (NTIC)',
            'كلية التكنولوجيات الحديثة للمعلومات والاتصال',
        ],
        'كلية العلوم التطبيقية': ['كلية العلوم التطبيقية'],
        'كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون': [
            'كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون',
        ],
    },
    'القطب الجامعي الرابع': {
        'كلية علوم الطبيعة والحياة': ['كلية علوم الطبيعة والحياة'],
    },
}
UNIVERSITY_ALIASES = [UNIVERSITY_NAME, 'جامعة قاصدي مرباح ورقلة']


def apply_academic_structure(apps, schema_editor):
    # Keep data updates in their own migration. PostgreSQL defers index creation
    # until the previous schema migration exits; mixing these updates with that
    # DDL can fail with "pending trigger events".
    database = schema_editor.connection.alias
    University = apps.get_model('core', 'University')
    Campus = apps.get_model('core', 'Campus')
    Faculty = apps.get_model('core', 'Faculty')
    DonorProfile = apps.get_model('core', 'DonorProfile')

    universities_manager = University.objects.using(database)
    campuses_manager = Campus.objects.using(database)
    faculties_manager = Faculty.objects.using(database)
    donors_manager = DonorProfile.objects.using(database)

    university, _ = universities_manager.get_or_create(name=UNIVERSITY_NAME)
    university.is_active = True
    university.save(using=database, update_fields=['is_active'])
    universities = list(universities_manager.filter(name__in=UNIVERSITY_ALIASES))
    campus_targets = {}
    faculty_targets = {}

    for campus_name, faculty_groups in STRUCTURE.items():
        campus, _ = campuses_manager.get_or_create(university=university, name=campus_name)
        campus.is_active = True
        campus.save(using=database, update_fields=['is_active'])
        campus_targets[campus_name] = campus
        for faculty_name in faculty_groups:
            faculty, _ = faculties_manager.get_or_create(campus=campus, name=faculty_name)
            faculty.is_active = True
            faculty.save(using=database, update_fields=['is_active'])
            faculty_targets[faculty_name] = (campus, faculty)

    source_campuses = campuses_manager.filter(
        university_id__in=[item.pk for item in universities]
    ).prefetch_related('faculties')
    for source_campus in source_campuses:
        for source_faculty in source_campus.faculties.all():
            target = next(
                (
                    (campus_targets[campus_name], faculty_targets[faculty_name][1])
                    for campus_name, group in STRUCTURE.items()
                    for faculty_name, aliases in group.items()
                    if source_faculty.name in aliases
                ),
                None,
            )
            if target:
                target_campus, target_faculty = target
                donors_manager.filter(faculty_id=source_faculty.pk).update(
                    university_id=university.pk,
                    campus_id=target_campus.pk,
                    faculty_id=target_faculty.pk,
                )

    campuses_manager.filter(university_id__in=[item.pk for item in universities]).update(is_active=False)
    faculties_manager.filter(campus__university_id__in=[item.pk for item in universities]).update(is_active=False)
    for campus in campus_targets.values():
        campuses_manager.filter(pk=campus.pk).update(is_active=True)
    for campus, faculty in faculty_targets.values():
        faculties_manager.filter(pk=faculty.pk).update(is_active=True)

    # Keep the canonical choices available to new registrants; retain all other
    # university/campus/faculty rows for historical donor records.
    universities_manager.exclude(pk=university.pk).update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [('core', '0007_remove_email_verification')]

    operations = [
        migrations.RunPython(apply_academic_structure, migrations.RunPython.noop),
    ]
