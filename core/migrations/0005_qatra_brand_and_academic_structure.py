from django.db import migrations, models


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


def migrate_structure(apps, schema_editor):
    University = apps.get_model('core', 'University')
    Campus = apps.get_model('core', 'Campus')
    Faculty = apps.get_model('core', 'Faculty')
    DonorProfile = apps.get_model('core', 'DonorProfile')

    university, _ = University.objects.get_or_create(name=UNIVERSITY_NAME)
    university.is_active = True
    university.save(update_fields=['is_active'])
    universities = list(University.objects.filter(name__in=UNIVERSITY_ALIASES))
    campus_targets = {}
    faculty_targets = {}

    for campus_name, faculty_groups in STRUCTURE.items():
        campus, _ = Campus.objects.get_or_create(university=university, name=campus_name)
        campus.is_active = True
        campus.save(update_fields=['is_active'])
        campus_targets[campus_name] = campus
        for faculty_name in faculty_groups:
            faculty, _ = Faculty.objects.get_or_create(campus=campus, name=faculty_name)
            faculty.is_active = True
            faculty.save(update_fields=['is_active'])
            faculty_targets[faculty_name] = (campus, faculty)

    source_campuses = Campus.objects.filter(university_id__in=[u.pk for u in universities]).prefetch_related('faculties')
    for source_campus in source_campuses:
        for source_faculty in source_campus.faculties.all():
            target = next(
                ((campus, faculty) for campus_name, group in STRUCTURE.items()
                 for faculty_name, aliases in group.items() if source_faculty.name in aliases
                 for campus in [campus_targets[campus_name]]
                 for faculty in [faculty_targets[faculty_name][1]]),
                None,
            )
            if target:
                target_campus, target_faculty = target
                DonorProfile.objects.filter(faculty_id=source_faculty.pk).update(
                    university_id=university.pk,
                    campus_id=target_campus.pk,
                    faculty_id=target_faculty.pk,
                )

    Campus.objects.filter(university_id__in=[u.pk for u in universities]).update(is_active=False)
    Faculty.objects.filter(campus__university_id__in=[u.pk for u in universities]).update(is_active=False)
    for campus in campus_targets.values():
        Campus.objects.filter(pk=campus.pk).update(is_active=True)
    for campus, faculty in faculty_targets.values():
        Faculty.objects.filter(pk=faculty.pk).update(is_active=True)

    # Keep the canonical choices available to new registrants; retain all other
    # university/campus/faculty rows for historical donor records.
    University.objects.exclude(pk=university.pk).update(is_active=False)


class Migration(migrations.Migration):
    dependencies = [('core', '0004_normalize_legacy_donation_types')]

    operations = [
        migrations.AddField('university', 'is_active', models.BooleanField(db_index=True, default=True)),
        migrations.AddField('campus', 'is_active', models.BooleanField(db_index=True, default=True)),
        migrations.AddField('faculty', 'is_active', models.BooleanField(db_index=True, default=True)),
        # The data backfill runs in 0008 after this migration's deferred indexes commit.
    ]
