from django import forms
from django.utils import timezone

from accounts.models import Skill
from .models import Job, JobCategory


class JobForm(forms.ModelForm):
    skill_text = forms.CharField(required=False, label='Required skills', help_text='Comma-separated skills')

    class Meta:
        model = Job
        exclude = [
            'company', 'recruiter', 'required_skills', 'slug', 'view_count', 'created_at', 'updated_at',
            'minimum_experience', 'maximum_experience', 'minimum_salary', 'maximum_salary', 'salary_period',
            'number_of_openings', 'is_approved', 'is_featured',
        ]
        widgets = {
            'application_deadline': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 5}),
            'responsibilities': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        allowed_statuses = [Job.Status.DRAFT, Job.Status.PENDING]
        if self.instance.pk and self.instance.is_approved:
            allowed_statuses.extend([Job.Status.ACTIVE, Job.Status.CLOSED])
        self.fields['status'].choices = [choice for choice in Job.Status.choices if choice[0] in allowed_statuses]
        if self.instance.pk:
            self.fields['skill_text'].initial = ', '.join(self.instance.required_skills.values_list('name', flat=True))

    def save(self, commit=True):
        job = super().save(commit=False)
        job.minimum_experience = job.min_experience
        job.maximum_experience = job.max_experience
        job.minimum_salary = job.min_salary
        job.maximum_salary = job.max_salary
        job.salary_period = job.salary_type
        job.number_of_openings = job.openings
        if commit:
            job.save()
            self.save_m2m()
            names = [name.strip() for name in self.cleaned_data.get('skill_text', '').split(',') if name.strip()]
            job.required_skills.set([Skill.objects.get_or_create(name=name)[0] for name in names])
        return job

    def clean(self):
        cleaned = super().clean()
        deadline = cleaned.get('application_deadline')
        status = cleaned.get('status')
        if status in {Job.Status.ACTIVE, Job.Status.PENDING} and deadline and deadline < timezone.localdate():
            raise forms.ValidationError('Application deadline cannot be in the past when publishing a job.')
        return cleaned


class JobSearchForm(forms.Form):
    q = forms.CharField(required=False, label='Job title')
    skills = forms.CharField(required=False)
    company = forms.CharField(required=False)
    category = forms.ModelChoiceField(required=False, queryset=JobCategory.objects.all(), empty_label='Any category')
    location = forms.CharField(required=False)
    min_salary = forms.IntegerField(required=False, min_value=0)
    max_salary = forms.IntegerField(required=False, min_value=0)
    experience = forms.IntegerField(required=False, min_value=0)
    job_type = forms.ChoiceField(required=False, choices=[('', 'Any type')] + list(Job.JobType.choices))
    work_mode = forms.ChoiceField(required=False, choices=[('', 'Any mode')] + list(Job.WorkMode.choices))
    posted = forms.ChoiceField(required=False, choices=[('', 'Any time'), ('7', 'Last 7 days'), ('30', 'Last 30 days')])
    sort = forms.ChoiceField(required=False, choices=[('newest', 'Newest'), ('salary', 'Highest salary')])
