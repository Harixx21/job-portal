from django.db import migrations


def sync_assessment_status(apps, schema_editor):
    JobApplication = apps.get_model('applications', 'JobApplication')
    AssessmentAttempt = apps.get_model('assessments', 'AssessmentAttempt')
    latest_application_id = None

    attempts = AssessmentAttempt.objects.order_by(
        'application_id',
        '-started_at',
        '-pk',
    ).values_list('application_id', 'status', 'passed')
    for application_id, attempt_status, passed in attempts.iterator():
        if application_id == latest_application_id:
            continue
        latest_application_id = application_id
        if attempt_status == 'in_progress':
            assessment_status = 'in_progress'
        elif passed is True:
            assessment_status = 'passed'
        elif passed is False:
            assessment_status = 'failed'
        else:
            continue
        JobApplication.objects.filter(pk=application_id).update(
            assessment_status=assessment_status,
        )


class Migration(migrations.Migration):

    dependencies = [
        ('applications', '0005_jobapplication_assessment_status'),
        ('assessments', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(sync_assessment_status, migrations.RunPython.noop),
    ]
