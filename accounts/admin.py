from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Certification, CustomUser, Education, Experience, JobSeekerProfile, RecruiterProfile, Skill


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'is_email_verified', 'is_active', 'created_at']
    list_filter = ['role', 'is_email_verified', 'is_active', 'is_staff']
    search_fields = ['username', 'email', 'phone_number']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']
    fieldsets = UserAdmin.fieldsets + (('JobConnect', {'fields': ('phone_number', 'role', 'profile_photo', 'is_verified', 'is_email_verified', 'is_recruiter_verified', 'created_at', 'updated_at')}),)


@admin.register(JobSeekerProfile)
class JobSeekerProfileAdmin(admin.ModelAdmin):
    list_display = ['full_name', 'user', 'city', 'preferred_job_type', 'updated_at']
    list_filter = ['gender', 'city', 'preferred_job_type']
    search_fields = ['full_name', 'user__email', 'skills__name']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(RecruiterProfile)
class RecruiterProfileAdmin(admin.ModelAdmin):
    list_display = ['hr_identifier', 'full_name', 'user', 'designation', 'is_approved', 'is_verified']
    list_filter = ['is_approved', 'is_verified']
    search_fields = ['hr_identifier', 'full_name', 'user__email', 'designation', 'company_name']
    readonly_fields = ['approved_at', 'created_at', 'updated_at']


admin.site.register(Skill)
admin.site.register(Education)
admin.site.register(Experience)
admin.site.register(Certification)

# Register your models here.
