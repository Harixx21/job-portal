from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm
from django.db import transaction
from django.db.models import Q

from .models import CandidateSkill, Certification, CustomUser, Education, Experience, JobSeekerProfile, Project, RecruiterProfile, Skill


class RoleLoginForm(forms.Form):
    ROLE_CHOICES = [
        (CustomUser.Roles.EMPLOYEE, 'Employee'),
        (CustomUser.Roles.HR, 'HR'),
        (CustomUser.Roles.ADMIN, 'Admin'),
    ]

    login_identifier = forms.CharField(label='Username or Email')
    password = forms.CharField(label='Password', widget=forms.PasswordInput)
    selected_role = forms.ChoiceField(choices=ROLE_CHOICES, widget=forms.RadioSelect, initial=CustomUser.Roles.EMPLOYEE)
    remember_me = forms.BooleanField(required=False)

    error_messages = {
        'invalid_login': 'Invalid username/email or password.',
        'inactive': 'Your account is inactive. Please contact the administrator.',
        'unverified': 'Please complete Gmail OTP verification before logging in.',
        'role_mismatch': 'This account is not authorized for the selected login type.',
        'admin_forbidden': 'This account is not authorized for the selected login type.',
    }

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)
        self.fields['login_identifier'].widget.attrs.update({
            'placeholder': 'Enter your username or email',
            'autocomplete': 'username',
            'autofocus': True,
        })
        self.fields['password'].widget.attrs.update({
            'placeholder': 'Enter your password',
            'autocomplete': 'current-password',
        })

    def clean(self):
        login_identifier = self.cleaned_data.get('login_identifier')
        password = self.cleaned_data.get('password')
        selected_role = self.cleaned_data.get('selected_role')
        if login_identifier and password:
            self.user_cache = authenticate(self.request, username=login_identifier, password=password)
            if self.user_cache is None:
                inactive_user = CustomUser.objects.filter(Q(username__iexact=login_identifier) | Q(email__iexact=login_identifier), is_active=False).first()
                if inactive_user and inactive_user.check_password(password):
                    if not inactive_user.is_email_verified:
                        raise forms.ValidationError(self.error_messages['unverified'])
                    raise forms.ValidationError(self.error_messages['inactive'])
                raise forms.ValidationError(self.error_messages['invalid_login'])
            if not self.user_cache.is_active:
                raise forms.ValidationError(self.error_messages['inactive'])
            if not self.user_cache.is_email_verified and not self.user_cache.is_platform_admin:
                raise forms.ValidationError(self.error_messages['unverified'])
            if self.user_cache.role != selected_role:
                raise forms.ValidationError(self.error_messages['role_mismatch'])
            if selected_role == CustomUser.Roles.ADMIN and not self.user_cache.is_admin_user:
                raise forms.ValidationError(self.error_messages['admin_forbidden'])
        return self.cleaned_data

    def get_user(self):
        return self.user_cache


class BaseRegistrationForm(UserCreationForm):
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    phone_number = forms.CharField(max_length=20)
    terms_accepted = forms.BooleanField(
        required=True,
        label='I agree to the Terms and Conditions',
        error_messages={'required': 'You must accept the Terms and Conditions to create an account.'},
    )

    class Meta:
        model = CustomUser
        fields = ['username', 'email', 'phone_number', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['full_name'].widget.attrs.update({'placeholder': 'Enter your full name', 'autocomplete': 'name'})
        self.fields['username'].widget.attrs.update({'placeholder': 'Choose a username', 'autocomplete': 'username'})
        self.fields['email'].widget.attrs.update({'placeholder': 'Enter your email address', 'autocomplete': 'email'})
        self.fields['phone_number'].widget.attrs.update({'placeholder': 'Enter your phone number', 'autocomplete': 'tel'})
        self.fields['password1'].widget.attrs.update({'placeholder': 'Create a strong password', 'autocomplete': 'new-password'})
        self.fields['password2'].widget.attrs.update({'placeholder': 'Confirm your password', 'autocomplete': 'new-password'})

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email


class JobSeekerRegistrationForm(BaseRegistrationForm):
    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = CustomUser.Roles.EMPLOYEE
        user.first_name = self.cleaned_data['full_name']
        user.email = self.cleaned_data['email']
        user.is_active = False
        user.is_email_verified = False
        if commit:
            with transaction.atomic():
                user.save()
                JobSeekerProfile.objects.create(
                    user=user,
                    full_name=self.cleaned_data['full_name'],
                    phone_number=user.phone_number,
                )
        return user


class RecruiterRegistrationForm(BaseRegistrationForm):
    company_name = forms.CharField(max_length=180)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['company_name'].widget.attrs.update({
            'placeholder': 'Enter your company name',
            'autocomplete': 'organization',
        })

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = CustomUser.Roles.HR
        user.first_name = self.cleaned_data['full_name']
        user.email = self.cleaned_data['email']
        user.is_active = False
        user.is_email_verified = False
        user.is_recruiter_verified = False
        user.is_verified = False
        if commit:
            with transaction.atomic():
                user.save()
                RecruiterProfile.objects.create(
                    user=user,
                    full_name=self.cleaned_data['full_name'],
                    phone_number=user.phone_number,
                    company_name=self.cleaned_data['company_name'],
                )
        return user


class EmailOTPVerificationForm(forms.Form):
    code = forms.CharField(label='Email OTP', max_length=6, min_length=6)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].widget.attrs.update({
            'placeholder': 'Enter 6-digit OTP',
            'inputmode': 'numeric',
            'autocomplete': 'one-time-code',
        })


class JobSeekerProfileForm(forms.ModelForm):
    skill_text = forms.CharField(required=False, help_text='Comma-separated skills')

    class Meta:
        model = JobSeekerProfile
        exclude = ['user', 'skills', 'profile_completion', 'created_at', 'updated_at']
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'career_objective': forms.Textarea(attrs={'rows': 4}),
            'career_summary': forms.Textarea(attrs={'rows': 4}),
            'address': forms.Textarea(attrs={'rows': 3}),
            'resume': forms.FileInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['skill_text'].initial = ', '.join(self.instance.skills.values_list('name', flat=True))

    def save(self, commit=True):
        profile = super().save(commit)
        if commit:
            names = [name.strip() for name in self.cleaned_data.get('skill_text', '').split(',') if name.strip()]
            profile.skills.set([Skill.objects.get_or_create(name=name)[0] for name in names])
        return profile


class RecruiterProfileForm(forms.ModelForm):
    class Meta:
        model = RecruiterProfile
        exclude = ['user', 'is_verified', 'is_approved', 'approved_at', 'approved_by', 'created_at', 'updated_at']


class CandidateSkillForm(forms.ModelForm):
    skill_name = forms.CharField(label='Skill')

    class Meta:
        model = CandidateSkill
        fields = ['skill_name', 'proficiency_level']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['skill_name'].initial = self.instance.skill.name

    def save(self, commit=True):
        skill_name = self.cleaned_data['skill_name'].strip()
        skill, _ = Skill.objects.get_or_create(name=skill_name)
        instance = super().save(commit=False)
        instance.skill = skill
        if commit:
            instance.save()
        return instance


class EducationForm(forms.ModelForm):
    class Meta:
        model = Education
        exclude = ['candidate']

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.institution_name and not instance.institution:
            instance.institution = instance.institution_name
        if instance.institution and not instance.institution_name:
            instance.institution_name = instance.institution
        if commit:
            instance.save()
        return instance


class ExperienceForm(forms.ModelForm):
    class Meta:
        model = Experience
        exclude = ['candidate']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.company_name and not instance.company:
            instance.company = instance.company_name
        if instance.company and not instance.company_name:
            instance.company_name = instance.company
        if instance.job_title and not instance.title:
            instance.title = instance.job_title
        if instance.title and not instance.job_title:
            instance.job_title = instance.title
        if commit:
            instance.save()
        return instance


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        exclude = ['candidate', 'created_at', 'updated_at']
        widgets = {'description': forms.Textarea(attrs={'rows': 4})}


class CertificationForm(forms.ModelForm):
    class Meta:
        model = Certification
        exclude = ['candidate']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'issued_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def save(self, commit=True):
        instance = super().save(commit=False)
        if instance.title and not instance.name:
            instance.name = instance.title
        if instance.name and not instance.title:
            instance.title = instance.name
        if instance.organization and not instance.issuer:
            instance.issuer = instance.organization
        if instance.issuer and not instance.organization:
            instance.organization = instance.issuer
        if instance.issue_date and not instance.issued_date:
            instance.issued_date = instance.issue_date
        if instance.issued_date and not instance.issue_date:
            instance.issue_date = instance.issued_date
        if commit:
            instance.save()
        return instance
