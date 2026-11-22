from django.contrib import admin

from .models import Job, JobCategory, SavedJob


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ['title', 'company', 'category', 'location', 'job_type', 'status', 'is_approved', 'view_count', 'application_deadline']
    list_filter = ['status', 'is_approved', 'is_featured', 'category', 'job_type', 'work_mode']
    search_fields = ['title', 'company__name', 'location', 'required_skills__name']
    ordering = ['-created_at']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(JobCategory)
class JobCategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'icon']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(SavedJob)
class SavedJobAdmin(admin.ModelAdmin):
    list_display = ['candidate', 'job', 'created_at']
    search_fields = ['candidate__email', 'job__title']

# Register your models here.
