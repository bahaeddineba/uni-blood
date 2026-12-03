from django.db import migrations


def activate_accounts_previously_blocked_by_email_verification(apps, schema_editor):
    DonorProfile = apps.get_model('core', 'DonorProfile')
    User = apps.get_model('auth', 'User')
    database = schema_editor.connection.alias
    profile_ids = DonorProfile.objects.using(database).filter(
        email_verified=False,
        verification_status__in=('PENDING', 'APPROVED'),
    ).values_list('user_id', flat=True)
    User.objects.using(database).filter(pk__in=profile_ids, is_active=False).update(is_active=True)


class Migration(migrations.Migration):
    dependencies = [('core', '0006_donorprofile_email_verified')]

    operations = [
        migrations.RunPython(
            activate_accounts_previously_blocked_by_email_verification,
            migrations.RunPython.noop,
        ),
        migrations.RemoveField(
            model_name='donorprofile',
            name='email_verified',
        ),
    ]
