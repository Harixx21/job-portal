from django import forms

from .models import Company


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        exclude = ['recruiter', 'is_verified', 'is_approved', 'created_at', 'updated_at']
        widgets = {'description': forms.Textarea(attrs={'rows': 5}), 'address': forms.Textarea(attrs={'rows': 3})}
