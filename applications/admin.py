from django.contrib import admin

from .models import JobApplication


@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ['candidate', 'job', 'status', 'applied_at', 'updated_at']
    list_filter = ['status', 'interview_mode']
    search_fields = ['candidate__email', 'job__title', 'recruiter_note']
    ordering = ['-applied_at']
    readonly_fields = ['applied_at', 'updated_at']
    date_hierarchy = 'applied_at'

# Register your models here.
