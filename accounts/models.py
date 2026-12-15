from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse
from django.utils import timezone
import secrets

from .validators import validate_image_file, validate_resume_file
from .storage import PrivateResumeStorage


class CustomUser(AbstractUser):
    class Roles(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        HR = 'hr', 'HR / Recruiter'
        EMPLOYEE = 'employee', 'Employee / Job Seeker'

    email = models.EmailField(unique=True, db_index=True)
    phone_number = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=20, choices=Roles.choices, default=Roles.EMPLOYEE)
    profile_photo = models.ImageField(upload_to='profiles/photos/', blank=True, validators=[validate_image_file])
    is_verified = models.BooleanField(default=False)
    is_email_verified = models.BooleanField(default=False)
    is_recruiter_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ['email']

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['role', 'is_active'])]

    def __str__(self):
        return self.email or self.username

    @property
    def is_job_seeker(self):
        return self.role == self.Roles.EMPLOYEE

    @property
    def is_employee(self):
        return self.role == self.Roles.EMPLOYEE

    @property
    def is_recruiter(self):
        return self.role == self.Roles.HR

    @property
    def is_hr(self):
        return self.role == self.Roles.HR

    @property
    def is_platform_admin(self):
        return self.role == self.Roles.ADMIN and (self.is_staff or self.is_superuser)

    @property
    def is_admin_user(self):
        return self.is_platform_admin


class Skill(models.Model):
    name = models.CharField(max_length=80, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class JobSeekerProfile(models.Model):
    class Gender(models.TextChoices):
        MALE = 'male', 'Male'
        FEMALE = 'female', 'Female'
        OTHER = 'other', 'Other'

    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='jobseeker_profile')
    full_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=15, choices=Gender.choices, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, blank=True)
    profile_photo = models.ImageField(upload_to='jobseekers/photos/', blank=True, validators=[validate_image_file])
    professional_title = models.CharField(max_length=160, blank=True)
    career_summary = models.TextField(blank=True)
    career_objective = models.TextField(blank=True)
    qualification = models.CharField(max_length=180, blank=True)
    skills = models.ManyToManyField(Skill, blank=True, related_name='candidates')
    pincode = models.CharField(max_length=20, blank=True)
    total_experience = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    experience_years = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    current_salary = models.PositiveIntegerField(null=True, blank=True)
    expected_salary = models.PositiveIntegerField(null=True, blank=True)
    preferred_job_location = models.CharField(max_length=120, blank=True)
    preferred_location = models.CharField(max_length=120, blank=True)
    preferred_job_type = models.CharField(max_length=30, blank=True)
    preferred_work_mode = models.CharField(max_length=30, blank=True)
    resume = models.FileField(upload_to='resumes/', blank=True, storage=PrivateResumeStorage(), validators=[validate_resume_file])
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    portfolio_url = models.URLField(blank=True)
    profile_completion = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']
        indexes = [models.Index(fields=['city', 'preferred_job_type'])]

    def __str__(self):
        return self.full_name

    def get_absolute_url(self):
        return reverse('accounts:jobseeker_profile')

    def completion_percentage(self):
        fields = [
            self.full_name, self.phone_number, self.city, self.professional_title,
            self.career_summary or self.career_objective, self.expected_salary,
            self.preferred_location or self.preferred_job_location, self.preferred_job_type,
            self.preferred_work_mode, self.resume, self.linkedin_url,
        ]
        filled = sum(1 for value in fields if value)
        if self.skills.exists() or self.candidate_skills.exists():
            filled += 1
        return round((filled / 12) * 100)

    def missing_application_details(self):
        missing = []
        if not self.full_name:
            missing.append('full name')
        if not (self.phone_number or self.user.phone_number):
            missing.append('phone number')
        if not self.professional_title:
            missing.append('professional title')
        if not self.qualification:
            missing.append('qualification')
        if not (self.city or self.preferred_location or self.preferred_job_location):
            missing.append('location preference')
        if not self.preferred_job_type:
            missing.append('preferred job type')
        if not self.preferred_work_mode:
            missing.append('preferred work mode')
        if not (self.skills.exists() or self.candidate_skills.exists()):
            missing.append('skills')
        if not (self.resume and self.resume.name):
            missing.append('resume')
        return missing

    def is_application_ready(self):
        return not self.missing_application_details()

    def skill_names(self):
        names = set(self.skills.values_list('name', flat=True))
        names.update(self.candidate_skills.values_list('skill__name', flat=True))
        return sorted(name for name in names if name)

    def save(self, *args, **kwargs):
        if self.experience_years is not None:
            self.total_experience = self.experience_years
        elif self.total_experience is not None:
            self.experience_years = self.total_experience
        if self.preferred_location and not self.preferred_job_location:
            self.preferred_job_location = self.preferred_location
        if self.career_summary and not self.career_objective:
            self.career_objective = self.career_summary
        super().save(*args, **kwargs)


class CandidateSkill(models.Model):
    class Proficiency(models.TextChoices):
        BEGINNER = 'beginner', 'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED = 'advanced', 'Advanced'
        EXPERT = 'expert', 'Expert'

    candidate = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name='candidate_skills')
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name='candidate_levels')
    proficiency_level = models.CharField(max_length=20, choices=Proficiency.choices, default=Proficiency.INTERMEDIATE)

    class Meta:
        ordering = ['skill__name']
        constraints = [models.UniqueConstraint(fields=['candidate', 'skill'], name='unique_candidate_skill')]

    def __str__(self):
        return f'{self.candidate} - {self.skill}'


class Education(models.Model):
    candidate = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name='education')
    institution_name = models.CharField(max_length=180, blank=True)
    degree = models.CharField(max_length=150)
    institution = models.CharField(max_length=180)
    specialization = models.CharField(max_length=150, blank=True)
    start_year = models.PositiveIntegerField()
    end_year = models.PositiveIntegerField(null=True, blank=True)
    percentage_or_cgpa = models.CharField(max_length=40, blank=True)
    currently_studying = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-end_year', '-start_year']

    def __str__(self):
        return f'{self.degree} at {self.institution}'


class Experience(models.Model):
    candidate = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name='experience')
    company_name = models.CharField(max_length=180, blank=True)
    job_title = models.CharField(max_length=150, blank=True)
    employment_type = models.CharField(max_length=60, blank=True)
    title = models.CharField(max_length=150)
    company = models.CharField(max_length=180)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    currently_working = models.BooleanField(default=False)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f'{self.title} at {self.company}'


class Certification(models.Model):
    candidate = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name='certifications')
    title = models.CharField(max_length=160, blank=True)
    name = models.CharField(max_length=160)
    organization = models.CharField(max_length=160, blank=True)
    issuer = models.CharField(max_length=160, blank=True)
    issue_date = models.DateField(null=True, blank=True)
    issued_date = models.DateField(null=True, blank=True)
    credential_id = models.CharField(max_length=120, blank=True)
    credential_url = models.URLField(blank=True)

    class Meta:
        ordering = ['-issued_date', 'name']

    def __str__(self):
        return self.name


class Project(models.Model):
    candidate = models.ForeignKey(JobSeekerProfile, on_delete=models.CASCADE, related_name='projects')
    title = models.CharField(max_length=180)
    description = models.TextField()
    technologies = models.CharField(max_length=255, blank=True)
    project_url = models.URLField(blank=True)
    github_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        return self.title


class RecruiterProfile(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE, related_name='recruiter_profile')
    hr_identifier = models.CharField(max_length=24, unique=True, blank=True, null=True)
    full_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20, blank=True)
    designation = models.CharField(max_length=120, blank=True)
    department = models.CharField(max_length=120, blank=True)
    company_name = models.CharField(max_length=180, blank=True)
    company_location = models.CharField(max_length=180, blank=True)
    linkedin_url = models.URLField(blank=True)
    is_verified = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_hr_profiles')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['full_name']

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        if not self.hr_identifier:
            self.hr_identifier = f'HR-{secrets.token_hex(4).upper()}'
        if self.is_verified and not self.is_approved:
            self.is_approved = True
        if self.is_approved and not self.is_verified:
            self.is_verified = True
        super().save(*args, **kwargs)


class EmailOTP(models.Model):
    class Purpose(models.TextChoices):
        REGISTRATION = 'registration', 'Registration'

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='email_otps')
    code = models.CharField(max_length=6)
    code_hash = models.CharField(max_length=128, blank=True)
    purpose = models.CharField(max_length=30, choices=Purpose.choices, default=Purpose.REGISTRATION)
    is_used = models.BooleanField(default=False)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [models.Index(fields=['user', 'purpose', 'is_used', 'expires_at'])]

    def __str__(self):
        return f'{self.user.email} - {self.purpose}'

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at
