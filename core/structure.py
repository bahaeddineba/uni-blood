"""Canonical, user-facing academic structure for Qatra at Ouargla."""

from .models import Campus, Faculty, University


UNIVERSITY_NAME = 'جامعة قاصدي مرباح - ورقلة'
ACADEMIC_STRUCTURE = {
    'القطب الجامعي الأول': ['كلية الرياضيات وعلوم المادة', 'كلية الطب'],
    'القطب الجامعي الثاني': [
        'كلية العلوم الاقتصادية والعلوم التجارية وعلوم التسيير',
        'كلية الحقوق والعلوم السياسية',
        'كلية الآداب واللغات',
        'كلية العلوم الإنسانية والاجتماعية',
    ],
    'القطب الجامعي الثالث': [
        'كلية التكنولوجيات الحديثة للمعلومات والاتصال',
        'كلية العلوم التطبيقية',
        'كلية المحروقات والطاقات المتجددة وعلوم الأرض والكون',
    ],
    'القطب الجامعي الرابع': ['كلية علوم الطبيعة والحياة'],
}


def ensure_ouargla_structure():
    """Create/activate the canonical choices and archive obsolete choices."""
    university, _ = University.objects.get_or_create(name=UNIVERSITY_NAME)
    university.is_active = True
    university.save(update_fields=['is_active'])

    active_campus_ids = []
    active_faculty_ids = []
    for campus_name, faculty_names in ACADEMIC_STRUCTURE.items():
        campus, _ = Campus.objects.get_or_create(university=university, name=campus_name)
        campus.is_active = True
        campus.save(update_fields=['is_active'])
        active_campus_ids.append(campus.pk)
        for faculty_name in faculty_names:
            faculty, _ = Faculty.objects.get_or_create(campus=campus, name=faculty_name)
            faculty.is_active = True
            faculty.save(update_fields=['is_active'])
            active_faculty_ids.append(faculty.pk)

    Campus.objects.filter(university=university).exclude(pk__in=active_campus_ids).update(is_active=False)
    Faculty.objects.filter(campus__university=university).exclude(pk__in=active_faculty_ids).update(is_active=False)
    University.objects.exclude(pk=university.pk).update(is_active=False)
    return university
