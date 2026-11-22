from django.db import migrations, models

import accounts.storage
import accounts.validators


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0008_emailotp_failed_attempts'),
    ]

    operations = [
        migrations.AlterField(
            model_name='jobseekerprofile',
            name='resume',
            field=models.FileField(
                blank=True,
                storage=accounts.storage.PrivateResumeStorage(),
                upload_to='resumes/',
                validators=[accounts.validators.validate_resume_file],
            ),
        ),
    ]