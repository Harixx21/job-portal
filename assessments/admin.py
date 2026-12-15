from django.contrib import admin

from .models import AssessmentAnswer, AssessmentAttempt, AssessmentOption, AssessmentQuestion, AssessmentTest


class AssessmentOptionInline(admin.TabularInline):
    model = AssessmentOption
    extra = 0


class AssessmentQuestionInline(admin.TabularInline):
    model = AssessmentQuestion
    extra = 0


@admin.register(AssessmentTest)
class AssessmentTestAdmin(admin.ModelAdmin):
    list_display = ['title', 'job', 'created_by', 'is_published', 'allow_retakes', 'created_at']
    list_filter = ['is_published', 'allow_retakes']
    search_fields = ['title', 'job__title', 'job__company__name']
    inlines = [AssessmentQuestionInline]


@admin.register(AssessmentQuestion)
class AssessmentQuestionAdmin(admin.ModelAdmin):
    list_display = ['assessment', 'position', 'marks']
    inlines = [AssessmentOptionInline]


@admin.register(AssessmentAttempt)
class AssessmentAttemptAdmin(admin.ModelAdmin):
    list_display = ['assessment', 'application', 'attempt_number', 'status', 'score', 'passed', 'submitted_at']
    list_filter = ['status', 'passed']
    readonly_fields = ['started_at', 'submitted_at', 'score', 'passed']


@admin.register(AssessmentAnswer)
class AssessmentAnswerAdmin(admin.ModelAdmin):
    list_display = ['attempt', 'question', 'selected_option']
