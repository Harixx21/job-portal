from datetime import timedelta
import logging

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.db.models import Count, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.http import urlsafe_base64_decode
from django.utils.dateparse import parse_date
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

from accounts.models import (CandidateSkill, CustomUser, Education, Experience, JobSeekerProfile,
                             RecruiterProfile, Skill)
from accounts.services import send_registration_otp, verify_registration_otp
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job, SavedJob
from notifications.models import Conversation, Notification
from .permissions import IsApprovedHR, IsApprovedHRAccount, IsJobSeeker, IsPlatformAdmin
from .serializers import (ApplicationSerializer, ApplicationStatusSerializer, CandidateSkillSerializer,
                          CompanySerializer, EducationSerializer, EmailOTPSerializer, EmailSerializer,
                          ExperienceSerializer, HRProfileSerializer, InterviewSerializer, JobSeekerProfileSerializer,
                          JobSerializer, LoginSerializer, LogoutSerializer, NotificationSerializer,
                          PasswordChangeSerializer, PasswordResetConfirmSerializer, RefreshSerializer,
                          RegisterSerializer, SafeUserSerializer, SavedJobSerializer, ResumeUploadSerializer)

User = get_user_model()
logger = logging.getLogger(__name__)


def token_blacklist_storage_ready():
    """Do not issue or process revocable JWTs until their dependency tables exist."""
    try:
        return OutstandingToken._meta.db_table in connection.introspection.table_names()
    except DatabaseError:
        return False


class LoginView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_login'
    @extend_schema(request=LoginSerializer, responses={200: SafeUserSerializer, 401: dict, 503: dict})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identifier = serializer.validated_data['username']
        user = authenticate(request, username=identifier, password=serializer.validated_data['password'])
        if not user or not user.is_active or not user.is_email_verified:
            return Response({'error': 'Invalid credentials or account is not verified.'}, status=401)
        if not token_blacklist_storage_ready():
            return Response({'error': 'JWT revocation storage is not initialized.'}, status=503)
        refresh = RefreshToken.for_user(user)
        refresh['role'] = user.role
        return Response({'access': str(refresh.access_token), 'refresh': str(refresh), 'user': SafeUserSerializer(user).data})


class RegisterView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_register'
    @extend_schema(request=RegisterSerializer, responses={201: dict})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        role = request.data.get('role', 'employee')
        if role not in ('employee', 'hr'):
            raise ValidationError({'role': 'Choose employee or hr.'})
        with transaction.atomic():
            user = User(username=data['username'], email=data['email'], phone_number=data.get('phone_number', ''),
                        first_name=data.get('first_name', ''), last_name=data.get('last_name', ''), role=role,
                        is_active=False, is_email_verified=False)
            user.set_password(data['password'])
            user.save()
            if role == 'employee':
                JobSeekerProfile.objects.create(user=user, full_name=(user.get_full_name() or user.username), phone_number=user.phone_number)
            else:
                RecruiterProfile.objects.create(user=user, full_name=(user.get_full_name() or user.username), phone_number=user.phone_number)
            send_registration_otp(user)
        return Response({'detail': 'Registration accepted. Verify the email address using the OTP sent.'}, status=201)


class VerifyEmailView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_otp'
    @extend_schema(request=EmailOTPSerializer, responses={200: dict})
    def post(self, request):
        email, code = request.data.get('email'), request.data.get('code')
        user = User.objects.filter(email__iexact=email or '', is_active=False).first()
        if not user or not isinstance(code, str) or len(code) != 6 or not verify_registration_otp(user, code):
            return Response({'error': 'Invalid or expired verification code.'}, status=400)
        return Response({'detail': 'Email verified. Account activation is complete.'})


class ResendOTPView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_otp'
    @extend_schema(request=EmailSerializer, responses={200: dict})
    def post(self, request):
        email = request.data.get('email', '')
        user = User.objects.filter(email__iexact=email, is_active=False, is_email_verified=False).first()
        if user:
            try:
                send_registration_otp(user)
            except Exception:
                logger.exception('API registration OTP delivery failed for user id %s', user.pk)
        return Response({'detail': 'If verification is pending, a new code has been sent.'})


class TokenRefreshView(APIView):
    permission_classes = (AllowAny,)
    @extend_schema(request=RefreshSerializer, responses={200: dict, 401: dict, 503: dict})
    def post(self, request):
        if not token_blacklist_storage_ready():
            return Response({'error': 'JWT revocation storage is not initialized.'}, status=503)
        serializer = TokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            return Response({'error': 'Invalid or expired refresh token.'}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(serializer.validated_data)


class LogoutView(APIView):
    @extend_schema(request=LogoutSerializer, responses={204: None, 400: dict, 503: dict})
    def post(self, request):
        if not token_blacklist_storage_ready():
            return Response({'error': 'JWT revocation storage is not initialized.'}, status=503)
        try:
            RefreshToken(request.data.get('refresh', '')).blacklist()
        except (TokenError, ValueError, TypeError):
            return Response({'error': 'A valid refresh token is required.'}, status=400)
        return Response(status=204)


class PasswordChangeView(APIView):
    @extend_schema(request=PasswordChangeSerializer, responses={200: dict})
    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        if not request.user.check_password(serializer.validated_data['old_password']):
            raise ValidationError({'old_password': 'Current password is incorrect.'})
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        return Response({'detail': 'Password updated. Please authenticate again.'})


class PasswordResetView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_password_reset'
    @extend_schema(request=EmailSerializer, responses={200: dict})
    def post(self, request):
        form = PasswordResetForm({'email': request.data.get('email', '')})
        if form.is_valid():
            form.save(request=request, use_https=request.is_secure(),
                      email_template_name='emails/api_password_reset.txt',
                      html_email_template_name='emails/api_password_reset.html',
                      subject_template_name='emails/password_reset_subject.txt')
        return Response({'detail': 'If an eligible account exists, password reset instructions have been sent.'})


class PasswordResetConfirmView(APIView):
    permission_classes = (AllowAny,)
    throttle_scope = 'auth_password_reset'
    @extend_schema(responses={302: None})
    def get(self, request):
        uid = request.query_params.get('uid', '')
        token = request.query_params.get('token', '')
        if not uid or not token:
            raise ValidationError({'token': 'Invalid or expired reset token.'})
        return redirect('accounts:password_reset_confirm', uidb64=uid, token=token)

    @extend_schema(request=PasswordResetConfirmSerializer, responses={200: dict})
    def post(self, request):
        try:
            user_id = urlsafe_base64_decode(request.data.get('uid') or request.query_params.get('uid', '')).decode()
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise ValidationError({'token': 'Invalid or expired reset token.'})
        token = request.data.get('token') or request.query_params.get('token')
        if not token or not default_token_generator.check_token(user, token):
            raise ValidationError({'token': 'Invalid or expired reset token.'})
        from django.contrib.auth.password_validation import validate_password
        password = request.data.get('new_password', '')
        validate_password(password, user)
        user.set_password(password)
        user.save(update_fields=['password'])
        return Response({'detail': 'Password reset complete. Please sign in again.'})


class MeView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({'user': SafeUserSerializer(request.user).data,
                         'hr_approved': bool(getattr(getattr(request.user, 'recruiter_profile', None), 'is_approved', False)),
                         'company_approved': bool(getattr(getattr(getattr(request.user, 'recruiter_profile', None), 'company', None), 'is_approved', False))})


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = (IsJobSeeker,)
    serializer_class = JobSeekerProfileSerializer
    parser_classes = (JSONParser, MultiPartParser, FormParser)
    def get_object(self):
        return get_object_or_404(JobSeekerProfile.objects.prefetch_related('skills'), user=self.request.user)


class ResumeView(APIView):
    permission_classes = (IsJobSeeker,)
    serializer_class = JobSeekerProfileSerializer
    parser_classes = (MultiPartParser, FormParser)
    @extend_schema(responses={200: dict})
    def get(self, request):
        profile = get_object_or_404(JobSeekerProfile, user=request.user)
        if not profile.resume:
            return Response({'resume': None})
        return Response({'resume': {'name': profile.resume.name.rsplit('/', 1)[-1], 'size': profile.resume.size}})
    @extend_schema(request=ResumeUploadSerializer, responses={200: dict})
    def put(self, request):
        profile = get_object_or_404(JobSeekerProfile, user=request.user)
        upload = request.FILES.get('resume')
        if not upload:
            raise ValidationError({'resume': 'A resume file is required.'})
        from accounts.validators import validate_resume_file
        try:
            validate_resume_file(upload)
        except DjangoValidationError as exc:
            raise ValidationError({'resume': exc.messages})
        profile.resume = upload
        profile.save(update_fields=['resume', 'updated_at'])
        return Response({'resume': {'name': profile.resume.name.rsplit('/', 1)[-1], 'size': profile.resume.size}})
    def delete(self, request):
        profile = get_object_or_404(JobSeekerProfile, user=request.user)
        if profile.resume:
            profile.resume.delete(save=False)
            profile.resume = ''
            profile.save(update_fields=['resume', 'updated_at'])
        return Response(status=204)


class ResumeDownloadView(APIView):
    permission_classes = (IsJobSeeker,)
    @extend_schema(responses={200: bytes})
    def get(self, request):
        profile = get_object_or_404(JobSeekerProfile, user=request.user)
        if not profile.resume:
            from rest_framework.exceptions import NotFound
            raise NotFound('Resume not found.')
        try:
            return FileResponse(profile.resume.open('rb'), as_attachment=True, filename=profile.resume.name.rsplit('/', 1)[-1])
        except OSError:
            from rest_framework.exceptions import NotFound
            raise NotFound('Resume not found.')


class OwnedChildMixin:
    parent_attr = 'candidate'
    def get_queryset(self):
        profile = get_object_or_404(JobSeekerProfile, user=self.request.user)
        return self.model.objects.filter(**{self.parent_attr: profile})
    def perform_create(self, serializer):
        profile = get_object_or_404(JobSeekerProfile, user=self.request.user)
        serializer.save(**{self.parent_attr: profile})


class SkillListView(OwnedChildMixin, generics.ListCreateAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = CandidateSkill, CandidateSkillSerializer


class SkillDetailView(OwnedChildMixin, generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = CandidateSkill, CandidateSkillSerializer


class EducationListView(OwnedChildMixin, generics.ListCreateAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = Education, EducationSerializer


class EducationDetailView(OwnedChildMixin, generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = Education, EducationSerializer


class ExperienceListView(OwnedChildMixin, generics.ListCreateAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = Experience, ExperienceSerializer


class ExperienceDetailView(OwnedChildMixin, generics.RetrieveUpdateDestroyAPIView):
    permission_classes = (IsJobSeeker,)
    model, serializer_class = Experience, ExperienceSerializer


class JobViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (AllowAny,)
    serializer_class = JobSerializer
    queryset = Job.objects.none()
    def get_queryset(self):
        qs = Job.objects.filter(status=Job.Status.ACTIVE, is_approved=True,
                                company__is_approved=True, application_deadline__gte=timezone.localdate()).select_related('company', 'category').prefetch_related('required_skills')
        p = self.request.query_params
        for param, field in [('location', 'location__icontains'), ('job_type', 'job_type'), ('work_mode', 'work_mode')]:
            if p.get(param): qs = qs.filter(**{field: p[param]})
        if p.get('experience'):
            try: qs = qs.filter(min_experience__lte=int(p['experience']), max_experience__gte=int(p['experience']))
            except ValueError: raise ValidationError({'experience': 'Must be an integer.'})
        for key, lookup in [('min_salary', 'max_salary__gte'), ('max_salary', 'min_salary__lte')]:
            if p.get(key):
                try: qs = qs.filter(**{lookup: int(p[key])})
                except ValueError: raise ValidationError({key: 'Must be an integer.'})
        if p.get('skills'):
            qs = qs.filter(required_skills__name__in=[x.strip() for x in p['skills'].split(',') if x.strip()]).distinct()
        if p.get('search'):
            qs = qs.filter(Q(title__icontains=p['search']) | Q(description__icontains=p['search']) | Q(company__name__icontains=p['search']))
        ordering = p.get('ordering', '-created_at')
        if ordering.lstrip('-') not in ('created_at', 'title', 'application_deadline', 'min_salary', 'max_salary'):
            raise ValidationError({'ordering': 'Unsupported sort field.'})
        return qs.order_by(ordering)
    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        Job.objects.filter(pk=kwargs['pk']).update(view_count=__import__('django.db.models', fromlist=['F']).F('view_count') + 1)
        return response


class ApplicationViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (IsJobSeeker,)
    serializer_class = ApplicationSerializer
    queryset = JobApplication.objects.none()
    def get_throttles(self):
        if getattr(self, 'action', None) == 'submit':
            self.throttle_scope = 'application_submit'
        return super().get_throttles()
    def get_queryset(self):
        return JobApplication.objects.filter(candidate=self.request.user).select_related('job', 'job__company')
    @action(detail=True, methods=['post'])
    def withdraw(self, request, pk=None):
        app = self.get_object()
        if app.status in (JobApplication.Status.SELECTED, JobApplication.Status.REJECTED, JobApplication.Status.WITHDRAWN):
            raise ValidationError({'status': 'This application cannot be withdrawn.'})
        app.status = JobApplication.Status.WITHDRAWN
        app.save(update_fields=['status', 'updated_at'])
        return Response(ApplicationSerializer(app, context={'request': request}).data)
    @action(detail=False, methods=['post'], parser_classes=[MultiPartParser, FormParser, JSONParser])
    def submit(self, request):
        job = get_object_or_404(_public_jobs_for(request), pk=request.data.get('job'))
        if JobApplication.objects.filter(candidate=request.user, job=job).exists():
            raise ValidationError({'job': 'You have already applied for this job.'})
        profile = get_object_or_404(JobSeekerProfile, user=request.user)
        resume = request.FILES.get('resume')
        if resume:
            from accounts.validators import validate_resume_file
            try:
                validate_resume_file(resume)
            except DjangoValidationError as exc:
                raise ValidationError({'resume': exc.messages})
        elif profile.resume:
            resume = profile.resume
        else:
            raise ValidationError({'resume': 'Upload a resume before applying.'})
        if not profile.full_name:
            raise ValidationError({'profile': 'Complete your name before applying.'})
        from accounts.storage import PrivateResumeStorage
        try:
            with transaction.atomic():
                app = JobApplication(candidate=request.user, job=job, cover_letter=request.data.get('cover_letter', ''))
                if request.FILES.get('resume'):
                    app.resume = resume
                    app.save()
                else:
                    with resume.open('rb') as stream:
                        app.resume.save(resume.name.rsplit('/', 1)[-1], ContentFile(stream.read()), save=False)
                    app.save()
                Conversation.objects.get_or_create(application=app, defaults={'recruiter': job.recruiter, 'candidate': request.user})
                Notification.objects.create(user=job.recruiter, title='New job application', message=f'{profile.full_name} applied for {job.title}.', notification_type=Notification.Types.APPLICATION, related_url=f'/applications/{app.pk}/')
        except IntegrityError:
            raise ValidationError({'job': 'You have already applied for this job.'})
        from applications.views import send_application_emails
        send_application_emails(app)
        return Response(ApplicationSerializer(app, context={'request': request}).data, status=201)


def _public_jobs_for(request):
    return Job.objects.filter(status=Job.Status.ACTIVE, is_approved=True, company__is_approved=True,
                              application_deadline__gte=timezone.localdate())


class SavedJobViewSet(viewsets.ModelViewSet):
    permission_classes = (IsJobSeeker,)
    serializer_class = SavedJobSerializer
    queryset = SavedJob.objects.none()
    http_method_names = ('get', 'post', 'delete', 'head', 'options')
    def get_queryset(self):
        return SavedJob.objects.filter(candidate=self.request.user).select_related('job', 'job__company')
    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        page = self.paginate_queryset(qs)
        data = [{'id': item.id, 'job': JobSerializer(item.job).data, 'created_at': item.created_at} for item in (page if page is not None else qs)]
        return self.get_paginated_response(data) if page is not None else Response(data)
    def create(self, request, *args, **kwargs):
        job = get_object_or_404(_public_jobs_for(request), pk=request.data.get('job'))
        saved, created = SavedJob.objects.get_or_create(candidate=request.user, job=job)
        return Response({'id': saved.id, 'job': job.pk}, status=201 if created else 200)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    queryset = Notification.objects.none()
    def get_queryset(self): return Notification.objects.filter(user=self.request.user)
    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        item = self.get_object()
        item.is_read = True
        item.save(update_fields=['is_read'])
        return Response(NotificationSerializer(item).data)


class HRProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = HRProfileSerializer
    def get_queryset(self): return RecruiterProfile.objects.filter(user=self.request.user)
    def get_object(self):
        if self.request.user.role != 'hr': raise PermissionDenied()
        return get_object_or_404(self.get_queryset())


class HRCompanyView(generics.RetrieveUpdateAPIView):
    permission_classes = (IsApprovedHRAccount,)
    serializer_class = CompanySerializer
    def get_object(self): return get_object_or_404(Company, recruiter__user=self.request.user)
    def post(self, request, *args, **kwargs):
        if Company.objects.filter(recruiter__user=request.user).exists():
            raise ValidationError({'company': 'Company already exists. Use PATCH to update it.'})
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        recruiter = get_object_or_404(RecruiterProfile, user=request.user)
        company = serializer.save(recruiter=recruiter, is_approved=False, is_verified=False)
        return Response(self.get_serializer(company).data, status=201)


class HRJobViewSet(viewsets.ModelViewSet):
    permission_classes = (IsApprovedHR,)
    serializer_class = JobSerializer
    queryset = Job.objects.none()
    def get_queryset(self): return Job.objects.filter(recruiter=self.request.user).select_related('company').prefetch_related('required_skills')
    def perform_create(self, serializer):
        company = get_object_or_404(Company, recruiter__user=self.request.user)
        if not company.is_approved: raise PermissionDenied('Company approval is required.')
        serializer.save(company=company, recruiter=self.request.user,
                        status=Job.Status.PENDING, is_approved=False)
    def perform_update(self, serializer):
        serializer.save(status=Job.Status.PENDING, is_approved=False)
    @action(detail=True, methods=['post'])
    def close(self, request, pk=None):
        job = self.get_object()
        job.status, job.is_approved = Job.Status.CLOSED, False
        job.save(update_fields=['status', 'is_approved', 'updated_at'])
        return Response(JobSerializer(job).data)


class HRApplicantViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (IsApprovedHR,)
    serializer_class = ApplicationSerializer
    queryset = JobApplication.objects.none()
    def get_queryset(self):
        qs = JobApplication.objects.filter(job__recruiter=self.request.user).select_related('candidate', 'job', 'job__company').prefetch_related('candidate__jobseeker_profile__skills')
        if self.request.query_params.get('job'): qs = qs.filter(job_id=self.request.query_params['job'])
        if self.request.query_params.get('status'): qs = qs.filter(status=self.request.query_params['status'])
        return qs
    @action(detail=True, methods=['patch'])
    def status(self, request, pk=None):
        app = self.get_object()
        serializer = ApplicationStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        allowed = {JobApplication.Status.VIEWED, JobApplication.Status.UNDER_REVIEW, JobApplication.Status.SHORTLISTED, JobApplication.Status.INTERVIEW, JobApplication.Status.SELECTED, JobApplication.Status.REJECTED}
        if serializer.validated_data['status'] not in allowed: raise ValidationError({'status': 'Unsupported HR status transition.'})
        app.status = serializer.validated_data['status']
        app.save(update_fields=['status', 'updated_at'])
        Notification.objects.create(user=app.candidate, title='Application status updated', message=f'Your application for {app.job.title} is now {app.get_status_display()}.', notification_type=Notification.Types.STATUS)
        return Response(ApplicationSerializer(app, context={'request': request}).data)
    @action(detail=True, methods=['get'])
    def resume(self, request, pk=None):
        app = self.get_object()
        if not app.resume: raise ValidationError({'resume': 'No resume is available.'})
        try: return FileResponse(app.resume.open('rb'), as_attachment=True, filename=app.resume.name.rsplit('/', 1)[-1])
        except OSError: from rest_framework.exceptions import NotFound; raise NotFound('Resume not found.')


class InterviewViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (IsJobSeeker,)
    serializer_class = InterviewSerializer
    queryset = Interview.objects.none()
    def get_queryset(self): return Interview.objects.filter(candidate=self.request.user).select_related('application', 'application__job')


class HRInterviewViewSet(viewsets.ModelViewSet):
    permission_classes = (IsApprovedHR,)
    serializer_class = InterviewSerializer
    queryset = Interview.objects.none()
    def get_queryset(self): return Interview.objects.filter(recruiter=self.request.user).select_related('application', 'application__job')
    def perform_create(self, serializer):
        app = serializer.validated_data['application']
        if app.job.recruiter_id != self.request.user.pk: raise PermissionDenied()
        interview = serializer.save(recruiter=self.request.user, candidate=app.candidate)
        app.status = JobApplication.Status.INTERVIEW
        app.save(update_fields=['status', 'updated_at'])
        Notification.objects.create(user=app.candidate, title='Interview scheduled', message=f'An interview for {app.job.title} has been scheduled.', notification_type=Notification.Types.INTERVIEW)
    def perform_update(self, serializer):
        if 'application' in serializer.validated_data and serializer.validated_data['application'].job.recruiter_id != self.request.user.pk: raise PermissionDenied()
        application = serializer.validated_data.get('application')
        serializer.save(**({'candidate': application.candidate} if application else {}))
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        item = self.get_object()
        item.status = Interview.Status.COMPLETED
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        item = self.get_object()
        item.status = Interview.Status.CANCELLED
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)


class HRDashboardView(APIView):
    permission_classes = (IsApprovedHR,)
    @extend_schema(responses={200: dict})
    def get(self, request):
        jobs = Job.objects.filter(recruiter=request.user)
        apps = JobApplication.objects.filter(job__recruiter=request.user)
        return Response({'total_jobs': jobs.count(), 'active_jobs': jobs.filter(status=Job.Status.ACTIVE, is_approved=True).count(),
                         'total_applications': apps.count(), 'applications_by_status': list(apps.values('status').annotate(count=Count('id'))),
                         'interviews': Interview.objects.filter(recruiter=request.user).count()})


class AdminDashboardView(APIView):
    permission_classes = (IsPlatformAdmin,)
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({'users': User.objects.count(), 'hrs_pending': RecruiterProfile.objects.filter(is_approved=False).count(),
                         'companies_pending': Company.objects.filter(is_approved=False).count(), 'jobs_pending': Job.objects.filter(status=Job.Status.PENDING, is_approved=False).count(),
                         'applications': JobApplication.objects.count(), 'interviews': Interview.objects.count()})


class AdminReportsView(APIView):
    permission_classes = (IsPlatformAdmin,)
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({
            'jobs_by_status': list(Job.objects.values('status').annotate(count=Count('id')).order_by('status')),
            'jobs_by_type': list(Job.objects.values('job_type').annotate(count=Count('id')).order_by('job_type')),
            'applications_by_status': list(JobApplication.objects.values('status').annotate(count=Count('id')).order_by('status')),
            'interviews_by_status': list(Interview.objects.values('status').annotate(count=Count('id')).order_by('status')),
        })


class AdminBaseViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = (IsPlatformAdmin,)


class AdminUserViewSet(AdminBaseViewSet):
    serializer_class = SafeUserSerializer
    queryset = User.objects.all().order_by('id')
    @action(detail=True, methods=['post'])
    def deactivate(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk: raise ValidationError({'user': 'You cannot deactivate your own account.'})
        user.is_active = False
        user.save(update_fields=['is_active'])
        return Response({'id': user.pk, 'is_active': False})
    @action(detail=True, methods=['post'])
    def activate(self, request, pk=None):
        user = self.get_object()
        if not user.is_email_verified: raise ValidationError({'user': 'Email verification is required.'})
        user.is_active = True
        user.save(update_fields=['is_active'])
        return Response({'id': user.pk, 'is_active': True})


class AdminHRViewSet(AdminBaseViewSet):
    serializer_class = HRProfileSerializer
    queryset = RecruiterProfile.objects.select_related('user').all()
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        profile = self.get_object()
        if not profile.user.is_email_verified or not profile.user.is_active: raise ValidationError({'user': 'Active email-verified account required.'})
        profile.is_approved = profile.is_verified = profile.user.is_recruiter_verified = True
        profile.approved_by, profile.approved_at = request.user, timezone.now()
        profile.save(update_fields=['is_approved', 'is_verified', 'approved_by', 'approved_at', 'updated_at'])
        profile.user.save(update_fields=['is_recruiter_verified'])
        return Response(self.get_serializer(profile).data)
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        profile = self.get_object()
        profile.is_approved = profile.is_verified = profile.user.is_recruiter_verified = False
        profile.approved_by, profile.approved_at = request.user, timezone.now()
        profile.save(update_fields=['is_approved', 'is_verified', 'approved_by', 'approved_at', 'updated_at'])
        profile.user.save(update_fields=['is_recruiter_verified'])
        return Response(self.get_serializer(profile).data)


class AdminCompanyViewSet(AdminBaseViewSet):
    serializer_class = CompanySerializer
    queryset = Company.objects.select_related('recruiter', 'recruiter__user').all()
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        company = self.get_object()
        if not company.recruiter.is_approved or not company.recruiter.user.is_active: raise ValidationError({'company': 'Approved, active HR account required.'})
        company.is_approved = company.is_verified = True
        company.save(update_fields=['is_approved', 'is_verified', 'updated_at'])
        return Response(self.get_serializer(company).data)
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        company = self.get_object()
        company.is_approved = company.is_verified = False
        company.save(update_fields=['is_approved', 'is_verified', 'updated_at'])
        return Response(self.get_serializer(company).data)


class AdminJobViewSet(AdminBaseViewSet):
    serializer_class = JobSerializer
    queryset = Job.objects.select_related('company', 'recruiter').all()
    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        job = self.get_object()
        if not job.company.is_approved or job.application_deadline < timezone.localdate(): raise ValidationError({'job': 'Approved company and unexpired job required.'})
        job.is_approved, job.status = True, Job.Status.ACTIVE
        job.save(update_fields=['is_approved', 'status', 'updated_at'])
        return Response(self.get_serializer(job).data)
    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        job = self.get_object()
        job.is_approved, job.status = False, Job.Status.REJECTED
        job.save(update_fields=['is_approved', 'status', 'updated_at'])
        return Response(self.get_serializer(job).data)


class AdminApplicationViewSet(AdminBaseViewSet):
    serializer_class = ApplicationSerializer
    queryset = JobApplication.objects.select_related('candidate', 'job', 'job__company').all()
    @action(detail=True, methods=['get'])
    def resume(self, request, pk=None):
        app = self.get_object()
        if not app.resume:
            from rest_framework.exceptions import NotFound
            raise NotFound('Resume not found.')
        try:
            return FileResponse(app.resume.open('rb'), as_attachment=True, filename=app.resume.name.rsplit('/', 1)[-1])
        except OSError:
            from rest_framework.exceptions import NotFound
            raise NotFound('Resume not found.')
    @action(detail=True, methods=['patch'])
    def status(self, request, pk=None):
        app = self.get_object()
        serializer = ApplicationStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        app.status = serializer.validated_data['status']
        app.save(update_fields=['status', 'updated_at'])
        Notification.objects.create(user=app.candidate, title='Application status updated', message=f'Your application for {app.job.title} is now {app.get_status_display()}.', notification_type=Notification.Types.STATUS)
        return Response(self.get_serializer(app).data)


class AdminInterviewViewSet(AdminBaseViewSet):
    serializer_class = InterviewSerializer
    queryset = Interview.objects.select_related('candidate', 'recruiter', 'application').all()
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        item = self.get_object()
        item.status = Interview.Status.CANCELLED
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)
