from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone

from accounts.models import Skill
from companies.models import Company


class JobCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    icon = models.CharField(max_length=80, blank=True, default='bi-briefcase')

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'job categories'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Job(models.Model):
    class JobType(models.TextChoices):
        FULL_TIME = 'full_time', 'Full Time'
        PART_TIME = 'part_time', 'Part Time'
        INTERNSHIP = 'internship', 'Internship'
        CONTRACT = 'contract', 'Contract'
        FREELANCE = 'freelance', 'Freelance'

    class WorkMode(models.TextChoices):
        ONSITE = 'onsite', 'Onsite'
        REMOTE = 'remote', 'Remote'
        HYBRID = 'hybrid', 'Hybrid'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PENDING = 'pending_approval', 'Pending Approval'
        ACTIVE = 'active', 'Active'
        CLOSED = 'closed', 'Closed'
        REJECTED = 'rejected', 'Rejected'
        EXPIRED = 'expired', 'Expired'

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='jobs')
    recruiter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='posted_jobs')
    category = models.ForeignKey(JobCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='jobs')
    title = models.CharField(max_length=180, db_index=True)
    slug = models.SlugField(max_length=220, blank=True, db_index=True)
    description = models.TextField()
    responsibilities = models.TextField(blank=True)
    required_skills = models.ManyToManyField(Skill, related_name='jobs', blank=True)
    qualification = models.CharField(max_length=180, blank=True)
    min_experience = models.PositiveIntegerField(default=0)
    max_experience = models.PositiveIntegerField(default=0)
    minimum_experience = models.PositiveIntegerField(null=True, blank=True)
    maximum_experience = models.PositiveIntegerField(null=True, blank=True)
    min_salary = models.PositiveIntegerField(default=0)
    max_salary = models.PositiveIntegerField(default=0)
    minimum_salary = models.PositiveIntegerField(null=True, blank=True)
    maximum_salary = models.PositiveIntegerField(null=True, blank=True)
    salary_type = models.CharField(max_length=50, default='Annual')
    salary_period = models.CharField(max_length=50, blank=True)
    openings = models.PositiveIntegerField(default=1)
    number_of_openings = models.PositiveIntegerField(null=True, blank=True)
    job_type = models.CharField(max_length=30, choices=JobType.choices)
    work_mode = models.CharField(max_length=20, choices=WorkMode.choices)
    location = models.CharField(max_length=140, db_index=True)
    application_deadline = models.DateField()
    contact_email = models.EmailField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    is_approved = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    view_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'is_approved', 'application_deadline']),
            models.Index(fields=['job_type', 'work_mode', 'location']),
        ]

    def __str__(self):
        return f'{self.title} at {self.company}'

    def get_absolute_url(self):
        return reverse('jobs:detail', kwargs={'pk': self.pk})

    @property
    def is_expired(self):
        return self.application_deadline < timezone.localdate()

    def mark_expired_if_needed(self):
        if self.is_expired and self.status != self.Status.EXPIRED:
            self.status = self.Status.EXPIRED
            self.save(update_fields=['status', 'updated_at'])

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180] or 'job'
            self.slug = base
        if self.minimum_experience is not None:
            self.min_experience = self.minimum_experience
        else:
            self.minimum_experience = self.min_experience
        if self.maximum_experience is not None:
            self.max_experience = self.maximum_experience
        else:
            self.maximum_experience = self.max_experience
        if self.minimum_salary is not None:
            self.min_salary = self.minimum_salary
        else:
            self.minimum_salary = self.min_salary
        if self.maximum_salary is not None:
            self.max_salary = self.maximum_salary
        else:
            self.maximum_salary = self.max_salary
        if self.salary_period and not self.salary_type:
            self.salary_type = self.salary_period
        if self.salary_type and not self.salary_period:
            self.salary_period = self.salary_type
        if self.number_of_openings is not None:
            self.openings = self.number_of_openings
        else:
            self.number_of_openings = self.openings
        super().save(*args, **kwargs)


class SavedJob(models.Model):
    candidate = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='saved_jobs')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='saved_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['candidate', 'job'], name='unique_saved_job')]

    def __str__(self):
        return f'{self.candidate} saved {self.job}'

# Create your models here.
