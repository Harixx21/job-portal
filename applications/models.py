from django.conf import settings
from django.db import models

from accounts.validators import validate_resume_file
from accounts.storage import PrivateResumeStorage
from jobs.models import Job


class JobApplication(models.Model):
    class Status(models.TextChoices):
        APPLIED = 'applied', 'Applied'
        VIEWED = 'viewed', 'Viewed'
        UNDER_REVIEW = 'under_review', 'Under Review'
        SHORTLISTED = 'shortlisted', 'Shortlisted'
        INTERVIEW = 'interview_scheduled', 'Interview Scheduled'
        SELECTED = 'selected', 'Selected'
        REJECTED = 'rejected', 'Rejected'
        WITHDRAWN = 'withdrawn', 'Withdrawn'

    class AssessmentStatus(models.TextChoices):
        PENDING = 'pending', 'Pending'
        IN_PROGRESS = 'in_progress', 'In Progress'
        PASSED = 'passed', 'Passed'
        FAILED = 'failed', 'Failed'

    class InterviewMode(models.TextChoices):
        ONLINE = 'online', 'Online'
        OFFLINE = 'offline', 'Offline'
        PHONE = 'phone', 'Phone'

    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='applications')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='applications')
    resume = models.FileField(upload_to='applications/resumes/', storage=PrivateResumeStorage(), validators=[validate_resume_file])
    cover_letter = models.TextField(blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.APPLIED, db_index=True)
    assessment_status = models.CharField(
        max_length=20,
        choices=AssessmentStatus.choices,
        default=AssessmentStatus.PENDING,
        db_index=True,
    )
    recruiter_note = models.TextField(blank=True)
    interview_date = models.DateField(null=True, blank=True)
    interview_time = models.TimeField(null=True, blank=True)
    interview_mode = models.CharField(max_length=20, choices=InterviewMode.choices, blank=True)
    interview_link = models.URLField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']
        constraints = [models.UniqueConstraint(fields=['candidate', 'job'], name='unique_candidate_job_application')]
        indexes = [models.Index(fields=['status', 'applied_at'])]

    def __str__(self):
        return f'{self.candidate} -> {self.job}'


class Interview(models.Model):
    class Mode(models.TextChoices):
        ONLINE = 'online', 'Online'
        OFFLINE = 'offline', 'Offline'
        PHONE = 'phone', 'Phone'

    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'Scheduled'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'
        RESCHEDULED = 'rescheduled', 'Rescheduled'

    application = models.ForeignKey(JobApplication, on_delete=models.CASCADE, related_name='interviews')
    recruiter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='scheduled_interviews')
    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='candidate_interviews')
    interview_date = models.DateField()
    interview_time = models.TimeField()
    interview_mode = models.CharField(max_length=20, choices=Mode.choices)
    meeting_link = models.URLField(blank=True)
    location = models.CharField(max_length=255, blank=True)
    instructions = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['interview_date', 'interview_time']
        indexes = [models.Index(fields=['candidate', 'status', 'interview_date'])]

    def __str__(self):
        return f'{self.application} on {self.interview_date}'

# Create your models here.
