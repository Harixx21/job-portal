import logging
import smtplib
import socket
import traceback
from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView, PasswordResetConfirmView, PasswordResetView
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.utils import timezone

from .forms import (
    CandidateSkillForm,
    CertificationForm,
    EducationForm,
    ExperienceForm,
    EmailOTPVerificationForm,
    JobSeekerProfileForm,
    JobSeekerRegistrationForm,
    ProjectForm,
    RecruiterProfileForm,
    RecruiterRegistrationForm,
    RoleLoginForm,
)
from .models import CandidateSkill, Certification, CustomUser, Education, EmailOTP, Experience, JobSeekerProfile, Project, RecruiterProfile
from .rate_limits import rate_limit
from .services import send_registration_otp as issue_registration_otp, verify_registration_otp as verify_registration_otp_code


logger = logging.getLogger(__name__)


def role_redirect_url(user):
    if user.is_admin_user:
        return reverse_lazy('portal_admin:dashboard')
    if user.is_hr:
        profile, _ = RecruiterProfile.objects.get_or_create(user=user, defaults={'full_name': user.get_full_name() or user.username})
        if user.is_recruiter_verified and profile.is_approved:
            return reverse_lazy('hr:dashboard')
        return reverse_lazy('hr:approval_pending')
    if user.is_employee:
        return reverse_lazy('employee:dashboard')
    return None


def role_required(*roles):
    def decorator(view_func):
        @login_required
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles and not (CustomUser.Roles.ADMIN in roles and request.user.is_superuser):
                messages.error(request, 'You do not have permission to access that page.')
                target = role_redirect_url(request.user)
                if target:
                    return redirect(target)
                logout(request)
                return redirect('accounts:login')
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


def is_approved_hr(user):
    return (
        user.is_authenticated
        and user.role == CustomUser.Roles.HR
        and user.is_active
        and user.is_email_verified
        and user.is_recruiter_verified
        and RecruiterProfile.objects.filter(
            user=user,
            is_approved=True,
            company__is_approved=True,
        ).exists()
    )


def approved_hr_required(view_func):
    @role_required(CustomUser.Roles.HR)
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_approved_hr(request.user):
            messages.error(
                request,
                'Your HR account must be approved before managing assessments or accessing candidate records.',
            )
            return redirect('hr:approval_pending')
        return view_func(request, *args, **kwargs)
    return wrapper


def employee_required(view_func):
    return role_required(CustomUser.Roles.EMPLOYEE)(view_func)


def job_seeker_required(view_func):
    return employee_required(view_func)


def hr_required(view_func):
    return role_required(CustomUser.Roles.HR)(view_func)


def recruiter_required(view_func):
    return hr_required(view_func)


def admin_required(view_func):
    return role_required(CustomUser.Roles.ADMIN)(view_func)


@method_decorator(rate_limit('login', 10, 900, lambda request, args, kwargs: request.POST.get('login_identifier', '').strip().lower(), identity_limit=5), name='dispatch')
class RoleLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = RoleLoginForm

    def dispatch(self, request, *args, **kwargs):
        try:
            return super().dispatch(request, *args, **kwargs)
        except Exception as error:
            _log_safe_exception('Login request failed', error)
            raise

    def get_success_url(self):
        target = role_redirect_url(self.request.user)
        if target:
            return target
        logout(self.request)
        messages.error(self.request, 'Invalid account role. Please contact the administrator.')
        return reverse_lazy('accounts:login')

    def form_valid(self, form):
        if not form.cleaned_data.get('remember_me'):
            self.request.session.set_expiry(0)
        return super().form_valid(form)


class UserLogoutView(LogoutView):
    pass


@method_decorator(rate_limit('password-reset', 10, 3600, lambda request, args, kwargs: request.POST.get('email', '').strip().lower(), identity_limit=5), name='dispatch')
class UserPasswordResetView(PasswordResetView):
    template_name = 'accounts/password_reset.html'
    email_template_name = 'emails/password_reset.txt'
    html_email_template_name = 'emails/password_reset.html'
    success_url = reverse_lazy('accounts:login')

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except (smtplib.SMTPException, OSError) as error:
            frames = traceback.extract_tb(error.__traceback__)
            locations = ' > '.join(
                '{}:{}'.format(frame.name, frame.lineno)
                for frame in frames[-5:]
            )
            logger.error(
                'Password reset email delivery failed; exception_type=%s; frames=%s',
                type(error).__name__,
                locations,
            )
            return redirect(self.success_url)


@method_decorator(rate_limit('password-reset-confirm', 10, 3600), name='dispatch')
class UserPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class UserPasswordChangeView(PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('dashboard:home')


def register(request):
    return render(request, 'accounts/register.html')


def password_reset_complete(request):
    return render(request, 'accounts/password_reset_complete.html')


def send_registration_otp(user):
    return issue_registration_otp(user, mailer=send_mail)


def redirect_to_otp(user):
    return redirect('accounts:verify_registration_otp', user_id=user.pk)


def _log_safe_exception(context_label, error):
    frames = traceback.extract_tb(error.__traceback__)
    locations = ' > '.join(
        '{}:{}'.format(frame.name, frame.lineno)
        for frame in frames[-5:]
    )
    logger.error(
        '%s; exception_type=%s; frames=%s',
        context_label,
        type(error).__name__,
        locations,
    )


def _safe_set_otp_cooldown(user_id):
    try:
        cache.set(f'otp-resend-cooldown:{user_id}', True, timeout=60)
    except Exception as error:
        logger.warning(
            'Unable to store OTP resend cooldown for user id %s; exception_type=%s',
            user_id,
            type(error).__name__,
        )


def _safe_get_otp_cooldown(user_id):
    try:
        return bool(cache.get(f'otp-resend-cooldown:{user_id}'))
    except Exception as error:
        logger.warning(
            'Unable to read OTP resend cooldown for user id %s; exception_type=%s',
            user_id,
            type(error).__name__,
        )
        return False


def _register_account(request, form_class, title, success_message):
    form = form_class(request.POST or None)
    if request.method == 'POST':
        try:
            is_valid = form.is_valid()
        except Exception as error:
            _log_safe_exception('Registration form validation failed', error)
            raise
        if is_valid:
            try:
                user = form.save()
            except IntegrityError:
                form.add_error(None, 'An account with this username or email already exists.')
            except Exception as error:
                _log_safe_exception('Registration account creation failed', error)
                raise
            else:
                try:
                    send_registration_otp(user)
                except (smtplib.SMTPException, OSError, socket.timeout, ValueError) as error:
                    logger.error(
                        'Registration OTP delivery failed for user id %s; exception_type=%s',
                        user.pk,
                        type(error).__name__,
                    )
                    messages.error(
                        request,
                        'Your account was created but the verification email could not be sent. '
                        'Use resend OTP after checking your email settings.',
                    )
                except Exception as error:
                    _log_safe_exception('Registration OTP processing failed', error)
                    raise
                else:
                    messages.success(request, success_message)
                _safe_set_otp_cooldown(user.pk)
                return redirect_to_otp(user)
    return render(request, 'accounts/register_form.html', {'form': form, 'title': title})


@rate_limit('registration', 10, 3600)
def register_jobseeker(request):
    return _register_account(
        request,
        JobSeekerRegistrationForm,
        'Employee Registration',
        'OTP sent to your email. Verify it to activate your Employee account.',
    )


@rate_limit('registration', 10, 3600)
def register_recruiter(request):
    return _register_account(
        request,
        RecruiterRegistrationForm,
        'HR Registration',
        'OTP sent to your email. Verify it to submit your HR account for admin approval.',
    )


@rate_limit('otp-resend', 10, 3600, lambda request, args, kwargs: kwargs.get('user_id'), identity_limit=5)
def resend_registration_otp(request, user_id):
    user = get_object_or_404(CustomUser, pk=user_id, is_email_verified=False, is_active=False)
    if request.method != 'POST':
        return redirect('accounts:verify_registration_otp', user_id=user.pk)
    if _safe_get_otp_cooldown(user.pk):
        messages.error(request, 'Please wait before requesting another verification code.')
        return redirect('accounts:verify_registration_otp', user_id=user.pk)
    recent_otp_count = EmailOTP.objects.filter(
        user=user,
        purpose=EmailOTP.Purpose.REGISTRATION,
        created_at__gte=timezone.now() - timedelta(hours=1),
    ).count()
    if recent_otp_count >= 5:
        messages.error(request, 'Too many verification codes were requested. Please try again later.')
        return redirect('accounts:verify_registration_otp', user_id=user.pk)
    try:
        send_registration_otp(user)
    except (smtplib.SMTPException, OSError, socket.timeout, ValueError) as error:
        logger.error(
            'Registration OTP resend failed for user id %s; exception_type=%s',
            user.pk,
            type(error).__name__,
        )
        messages.error(request, 'The verification email could not be sent. Please check the email service configuration and try again.')
    else:
        messages.success(request, 'A new verification OTP was sent to your email.')
    _safe_set_otp_cooldown(user.pk)
    return redirect('accounts:verify_registration_otp', user_id=user.pk)


@rate_limit('otp-verify', 20, 900, lambda request, args, kwargs: kwargs.get('user_id'), identity_limit=5)
def verify_registration_otp(request, user_id):
    user = get_object_or_404(CustomUser, pk=user_id, is_email_verified=False)
    form = EmailOTPVerificationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            verified = verify_registration_otp_code(user, form.cleaned_data['code'])
        except Exception as error:
            _log_safe_exception('OTP verification failed', error)
            raise
        if not verified:
            form.add_error('code', 'Invalid or expired OTP.')
        else:
            if user.is_hr:
                messages.success(request, 'Gmail verified. Admin approval is required before HR tools unlock. Please log in.')
            else:
                messages.success(request, 'Gmail verified successfully. Please log in to continue.')
            return redirect('accounts:login')
    return render(request, 'accounts/verify_otp.html', {'form': form, 'account': user})


@login_required
@rate_limit('email-verify', 10, 3600, lambda request, args, kwargs: request.user.pk, identity_limit=5)
def verify_email(request):
    if request.method != 'POST':
        return redirect('dashboard:home')
    if request.user.is_email_verified:
        messages.info(request, 'Your email is already verified.')
        return redirect('dashboard:home')
    try:
        send_registration_otp(request.user)
    except (smtplib.SMTPException, OSError, socket.timeout):
        logger.exception('Email verification challenge delivery failed for user id %s', request.user.pk)
        messages.error(request, 'The verification email could not be sent. Please check the email service configuration and try again.')
        return redirect('dashboard:home')
    messages.success(request, 'A verification OTP was sent to your email address.')
    return redirect('accounts:verify_registration_otp', user_id=request.user.pk)


@role_required(CustomUser.Roles.EMPLOYEE)
def jobseeker_profile(request):
    profile, _ = JobSeekerProfile.objects.get_or_create(user=request.user, defaults={'full_name': request.user.get_full_name() or request.user.username})
    form = JobSeekerProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        profile = form.save()
        profile.profile_completion = profile.completion_percentage()
        profile.save(update_fields=['profile_completion', 'updated_at'])
        if profile.is_application_ready():
            messages.success(request, 'Employee details completed. Matched jobs are ready.')
            return redirect('employee:dashboard')
        messages.success(request, 'Profile updated. Add the missing details to unlock matched jobs and applications.')
        return redirect('accounts:jobseeker_profile')
    return render(request, 'accounts/jobseeker_profile.html', {
        'form': form,
        'profile': profile,
        'missing_details': profile.missing_application_details(),
    })


@login_required
@rate_limit('profile-resume-download', 60, 3600, lambda request, args, kwargs: request.user.pk, methods=('GET',))
def download_profile_resume(request, profile_id):
    profile = get_object_or_404(JobSeekerProfile, pk=profile_id)
    permitted = request.user == profile.user or request.user.is_platform_admin
    if request.user.is_hr and not permitted and is_approved_hr(request.user):
        from applications.models import JobApplication

        permitted = JobApplication.objects.filter(
            candidate=profile.user,
            job__recruiter=request.user,
        ).exists()
    if not permitted:
        raise Http404
    if not profile.resume or not profile.resume.name:
        raise Http404
    try:
        resume = profile.resume.open('rb')
    except FileNotFoundError as error:
        raise Http404 from error
    filename = profile.resume.name.rsplit('/', 1)[-1]
    return FileResponse(resume, as_attachment=True, filename=filename)


def deny_public_resume_media(request, filename):
    raise Http404


@role_required(CustomUser.Roles.HR)
def recruiter_profile(request):
    profile, _ = RecruiterProfile.objects.get_or_create(user=request.user, defaults={'full_name': request.user.get_full_name() or request.user.username})
    form = RecruiterProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Recruiter profile updated.')
        return redirect('accounts:recruiter_profile')
    return render(request, 'accounts/recruiter_profile.html', {'form': form, 'profile': profile})


PROFILE_MODELS = {
    'skill': (CandidateSkill, CandidateSkillForm, 'Skill'),
    'education': (Education, EducationForm, 'Education'),
    'experience': (Experience, ExperienceForm, 'Experience'),
    'project': (Project, ProjectForm, 'Project'),
    'certification': (Certification, CertificationForm, 'Certification'),
}


@job_seeker_required
def profile_item_form(request, item_type, pk=None):
    model, form_class, label = PROFILE_MODELS[item_type]
    profile = request.user.jobseeker_profile
    instance = get_object_or_404(model, pk=pk, candidate=profile) if pk else None
    form = form_class(request.POST or None, instance=instance)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.candidate = profile
        item.save()
        if item_type == 'skill':
            profile.skills.add(item.skill)
            profile.profile_completion = profile.completion_percentage()
            profile.save(update_fields=['profile_completion', 'updated_at'])
        messages.success(request, f'{label} saved.')
        return redirect('accounts:jobseeker_profile')
    return render(request, 'accounts/profile_item_form.html', {'form': form, 'title': f'{label} details'})


@job_seeker_required
def profile_item_delete(request, item_type, pk):
    model, _, label = PROFILE_MODELS[item_type]
    profile = request.user.jobseeker_profile
    item = get_object_or_404(model, pk=pk, candidate=profile)
    if request.method == 'POST':
        skill = getattr(item, 'skill', None)
        item.delete()
        if item_type == 'skill' and skill and not profile.candidate_skills.filter(skill=skill).exists():
            profile.skills.remove(skill)
            profile.profile_completion = profile.completion_percentage()
            profile.save(update_fields=['profile_completion', 'updated_at'])
        messages.success(request, f'{label} deleted.')
        return redirect('accounts:jobseeker_profile')
    return render(request, 'confirm.html', {'object': item, 'action': 'delete'})
