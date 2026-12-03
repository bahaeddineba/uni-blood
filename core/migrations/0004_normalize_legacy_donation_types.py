from django.db import migrations


def normalize_legacy_donation_types(apps, schema_editor):
    Donation = apps.get_model('core', 'Donation')
    Donation.objects.filter(donation_type='تبرع بالدم').update(donation_type='BLOOD')


def restore_legacy_donation_types(apps, schema_editor):
    Donation = apps.get_model('core', 'Donation')
    Donation.objects.filter(donation_type='BLOOD').update(donation_type='تبرع بالدم')


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0003_seed_university_structure'),
    ]

    operations = [
        migrations.RunPython(normalize_legacy_donation_types, restore_legacy_donation_types),
    ]
