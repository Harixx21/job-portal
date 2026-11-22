from django.db import models
from django.urls import reverse

from accounts.models import RecruiterProfile
from accounts.validators import validate_image_file


class Company(models.Model):
    recruiter = models.OneToOneField(RecruiterProfile, on_delete=models.CASCADE, related_name='company')
    company_name = models.CharField(max_length=180, blank=True, db_index=True)
    name = models.CharField(max_length=180, db_index=True)
    company_logo = models.ImageField(upload_to='companies/logos/', blank=True, validators=[validate_image_file])
    logo = models.ImageField(upload_to='companies/logos/', blank=True, validators=[validate_image_file])
    cover_image = models.ImageField(upload_to='companies/covers/', blank=True, validators=[validate_image_file])
    industry = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    description = models.TextField()
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80)
    industry_type = models.CharField(max_length=120, blank=True)
    company_size = models.CharField(max_length=80, blank=True)
    founded_year = models.PositiveIntegerField(null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [models.Index(fields=['city', 'industry_type', 'is_approved'])]
        verbose_name_plural = 'companies'

    def __str__(self):
        return self.company_name or self.name

    def get_absolute_url(self):
        return reverse('companies:detail', kwargs={'pk': self.pk})

    def save(self, *args, **kwargs):
        if self.company_name and not self.name:
            self.name = self.company_name
        if self.name and not self.company_name:
            self.company_name = self.name
        if self.industry and not self.industry_type:
            self.industry_type = self.industry
        if self.industry_type and not self.industry:
            self.industry = self.industry_type
        if self.company_logo and not self.logo:
            self.logo = self.company_logo
        if self.logo and not self.company_logo:
            self.company_logo = self.logo
        if self.is_verified and not self.is_approved:
            self.is_approved = True
        if self.is_approved and not self.is_verified:
            self.is_verified = True
        super().save(*args, **kwargs)

# Create your models here.
