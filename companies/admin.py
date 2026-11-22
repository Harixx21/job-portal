from django.contrib import admin

from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'city', 'industry_type', 'is_approved', 'created_at']
    list_filter = ['is_approved', 'industry_type', 'city']
    search_fields = ['name', 'recruiter__full_name', 'city']
    ordering = ['name']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'

# Register your models here.
