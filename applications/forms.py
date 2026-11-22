from django import forms

from .models import Interview, JobApplication


class JobApplicationForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = ['resume', 'cover_letter']
        widgets = {'resume': forms.FileInput(), 'cover_letter': forms.Textarea(attrs={'rows': 5})}


class ApplicationStatusForm(forms.ModelForm):
    class Meta:
        model = JobApplication
        fields = ['status', 'recruiter_note', 'interview_date', 'interview_time', 'interview_mode', 'interview_link']
        widgets = {'interview_date': forms.DateInput(attrs={'type': 'date'}), 'interview_time': forms.TimeInput(attrs={'type': 'time'})}


class InterviewForm(forms.ModelForm):
    class Meta:
        model = Interview
        fields = ['interview_date', 'interview_time', 'interview_mode', 'meeting_link', 'location', 'instructions', 'status']
        widgets = {
            'interview_date': forms.DateInput(attrs={'type': 'date'}),
            'interview_time': forms.TimeInput(attrs={'type': 'time'}),
            'instructions': forms.Textarea(attrs={'rows': 4}),
        }
