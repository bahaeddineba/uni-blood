from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0005_qatra_brand_and_academic_structure')]

    operations = [
        migrations.AddField(
            model_name='donorprofile',
            name='email_verified',
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name='donorprofile',
            name='email_verified',
            field=models.BooleanField(default=False),
        ),
    ]
