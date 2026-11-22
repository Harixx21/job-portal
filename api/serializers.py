from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from drf_spectacular.utils import extend_schema_field
from accounts.models import (CandidateSkill, Certification, Education, Experience, JobSeekerProfile,
                              Project, RecruiterProfile, Skill)
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job, SavedJob
from notifications.models import Notification

User = get_user_model()


class SafeUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'phone_number', 'role', 'is_email_verified')
        read_only_fields = fields


class JobSeekerProfileSerializer(serializers.ModelSerializer):
    skills = serializers.SlugRelatedField(many=True, slug_field='name', queryset=Skill.objects.all(), required=False)
    resume_metadata = serializers.SerializerMethodField()
    class Meta:
        model = JobSeekerProfile
        exclude = ('user', 'resume')
        read_only_fields = ('profile_completion', 'created_at', 'updated_at', 'resume_metadata')
    @extend_schema_field(serializers.JSONField(allow_null=True))
    def get_resume_metadata(self, obj):
        if not obj.resume:
            return None
        try:
            return {'name': obj.resume.name.rsplit('/', 1)[-1], 'size': obj.resume.size}
        except (OSError, ValueError):
            return {'name': obj.resume.name.rsplit('/', 1)[-1], 'size': None}


class CandidateSkillSerializer(serializers.ModelSerializer):
    skill = serializers.SlugRelatedField(slug_field='name', queryset=Skill.objects.all())
    class Meta:
        model = CandidateSkill
        fields = ('id', 'skill', 'proficiency_level')


class EducationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Education
        exclude = ('candidate',)


class ExperienceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Experience
        exclude = ('candidate',)


class CertificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Certification
        exclude = ('candidate',)


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        exclude = ('candidate',)


class CompanyPublicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ('id', 'name', 'industry', 'website', 'description', 'city', 'state', 'country', 'company_logo')


class JobSerializer(serializers.ModelSerializer):
    company = CompanyPublicSerializer(read_only=True)
    required_skills = serializers.SlugRelatedField(many=True, slug_field='name', queryset=Skill.objects.all(), required=False)
    class Meta:
        model = Job
        fields = ('id', 'company', 'category', 'title', 'slug', 'description', 'responsibilities', 'required_skills',
                  'qualification', 'min_experience', 'max_experience', 'min_salary', 'max_salary', 'salary_type',
                  'openings', 'job_type', 'work_mode', 'location', 'application_deadline', 'status', 'is_approved', 'created_at')
        read_only_fields = ('id', 'company', 'slug', 'status', 'is_approved', 'created_at')


class ApplicationCandidateSerializer(serializers.ModelSerializer):
    user = SafeUserSerializer(read_only=True)
    skills = serializers.SerializerMethodField()
    class Meta:
        model = JobSeekerProfile
        fields = ('user', 'full_name', 'professional_title', 'qualification', 'city', 'skills')
    def get_skills(self, obj):
        return obj.skill_names()


class ApplicationSerializer(serializers.ModelSerializer):
    job = JobSerializer(read_only=True)
    candidate = SafeUserSerializer(read_only=True)
    candidate_profile = serializers.SerializerMethodField()
    resume_metadata = serializers.SerializerMethodField()
    class Meta:
        model = JobApplication
        fields = ('id', 'job', 'candidate', 'candidate_profile', 'cover_letter', 'applied_at', 'status', 'resume_metadata', 'interview_date', 'interview_time', 'interview_mode')
        read_only_fields = fields
    @extend_schema_field(serializers.JSONField(allow_null=True))
    def get_candidate_profile(self, obj):
        request = self.context.get('request')
        if request and request.user.role == 'hr':
            try: return ApplicationCandidateSerializer(obj.candidate.jobseeker_profile).data
            except JobSeekerProfile.DoesNotExist: return None
        return None
    @extend_schema_field(serializers.JSONField(allow_null=True))
    def get_resume_metadata(self, obj):
        try: return {'name': obj.resume.name.rsplit('/', 1)[-1], 'size': obj.resume.size}
        except (OSError, ValueError): return None


class ApplicationStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobApplication
        fields = ('status',)


class InterviewSerializer(serializers.ModelSerializer):
    application_id = serializers.PrimaryKeyRelatedField(source='application', queryset=JobApplication.objects.all(), write_only=True)
    class Meta:
        model = Interview
        fields = ('id', 'application_id', 'interview_date', 'interview_time', 'interview_mode', 'meeting_link', 'location', 'instructions', 'status', 'created_at')
        read_only_fields = ('id', 'status', 'created_at')


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ('id', 'title', 'message', 'notification_type', 'is_read', 'created_at')
        read_only_fields = ('id', 'title', 'message', 'notification_type', 'created_at')


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    def validate_new_password(self, value):
        validate_password(value, self.context['request'].user)
        return value


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists(): raise serializers.ValidationError('Account already exists.')
        return value.lower()
    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists(): raise serializers.ValidationError('Username is unavailable.')
        return value
    def validate_password(self, value):
        validate_password(value)
        return value


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)


class EmailOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r'^\d{6}$')


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField(required=False)
    token = serializers.CharField(required=False)
    new_password = serializers.CharField(write_only=True)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class SavedJobSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    job = serializers.IntegerField()
    created_at = serializers.DateTimeField(read_only=True)


class ResumeUploadSerializer(serializers.Serializer):
    resume = serializers.FileField()


class HRProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecruiterProfile
        exclude = ('user', 'approved_by')
        read_only_fields = ('hr_identifier', 'is_verified', 'is_approved', 'approved_at', 'created_at', 'updated_at')


class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        exclude = ('recruiter', 'is_verified', 'is_approved', 'created_at', 'updated_at')
        read_only_fields = ('id',)
