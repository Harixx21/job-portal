from django.db import migrations, models

import accounts.storage
import accounts.validators


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0009_alter_jobseekerprofile_resume'),
        ('applications', '0003_interview_interview_application_candida_0bb360_idx'),
    ]

    operations = [
        migrations.AlterField(
            model_name='jobapplication',
            name='resume',
            field=models.FileField(
                storage=accounts.storage.PrivateResumeStorage(),
                upload_to='applications/resumes/',
                validators=[accounts.validators.validate_resume_file],
            ),
        ),
    ]