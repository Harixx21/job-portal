from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Prefetch, Q
from django.db.models.functions import TruncMonth
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import CustomUser, JobSeekerProfile, RecruiterProfile
from accounts.views import admin_required, employee_required, hr_required, role_redirect_url
from applications.models import Interview, JobApplication
from assessments.models import AssessmentAttempt, AssessmentTest
from companies.models import Company
from jobs.models import Job, SavedJob
from jobs.views import match_percentage, recommended_jobs_for
from notifications.models import ContactMessage


def home(request):
    if not request.user.is_authenticated:
        return redirect('accounts:login')
    return redirect(role_redirect_url(request.user))


def public_home(request):
    featured_jobs = Job.objects.filter(status=Job.Status.ACTIVE, is_approved=True).select_related('company')[:6]
    companies = Company.objects.filter(is_approved=True)[:6]
    stats = {
        'jobs': Job.objects.count(),
        'companies': Company.objects.count(),
        'candidates': JobSeekerProfile.objects.count(),
        'recruiters': RecruiterProfile.objects.count(),
    }
    return render(request, 'home.html', {'featured_jobs': featured_jobs, 'companies': companies, 'stats': stats})


def about(request):
    return render(request, 'about.html')


def faq(request):
    return render(request, 'faq.html')


def privacy(request):
    return render(request, 'privacy.html')


def terms(request):
    return render(request, 'terms.html')


@login_required
def dashboard_home(request):
    return redirect(role_redirect_url(request.user))


@employee_required
def employee_dashboard(request):
    return jobseeker_dashboard(request)


@hr_required
def hr_dashboard(request):
    profile, _ = RecruiterProfile.objects.get_or_create(user=request.user, defaults={'full_name': request.user.get_full_name() or request.user.username})
    if not request.user.is_recruiter_verified or not profile.is_approved:
        return redirect('hr:approval_pending')
    return recruiter_dashboard(request)


@hr_required
def hr_approval_pending(request):
    return render(request, 'dashboard/hr_pending.html')


@admin_required
def portal_admin_dashboard(request):
    return admin_dashboard(request)


def jobseeker_dashboard(request):
    applications = JobApplication.objects.filter(candidate=request.user).select_related('job')[:5]
    profile, _ = JobSeekerProfile.objects.get_or_create(
        user=request.user,
        defaults={'full_name': request.user.get_full_name() or request.user.username},
    )
    missing_details = profile.missing_application_details()
    recommendations = recommended_jobs_for(request.user) if not missing_details else Job.objects.none()
    matches = {job.pk: match_percentage(profile, job) for job in recommendations}
    interviews = Interview.objects.filter(candidate=request.user, status=Interview.Status.SCHEDULED).select_related('application__job')[:5]
    notifications = request.user.notifications.all()[:5]
    attempt_prefetch = Prefetch(
        'attempts',
        queryset=AssessmentAttempt.objects.filter(application__candidate=request.user).order_by('-attempt_number'),
        to_attr='candidate_attempts',
    )
    test_prefetch = Prefetch(
        'job__assessment_tests',
        queryset=AssessmentTest.objects.filter(
            Q(is_published=True, archived_at__isnull=True)
            | Q(attempts__application__candidate=request.user)
        ).prefetch_related(attempt_prefetch),
        to_attr='published_assessments',
    )
    assessment_applications = JobApplication.objects.filter(candidate=request.user).filter(
        Q(job__assessment_tests__is_published=True, job__assessment_tests__archived_at__isnull=True)
        | Q(
            job__assessment_tests__attempts__application__candidate=request.user,
        )
    ).select_related('job', 'job__company').prefetch_related(test_prefetch).distinct()
    assessment_rows = []
    for application in assessment_applications:
        for assessment in application.job.published_assessments:
            attempt = next(
                (item for item in assessment.candidate_attempts if item.application_id == application.pk),
                None,
            )
            assessment_rows.append({
                'application': application,
                'test': assessment,
                'attempt': attempt,
            })
    return render(request, 'dashboard/jobseeker.html', {
        'applications': applications,
        'recommendations': recommendations,
        'matches': matches,
        'profile': profile,
        'saved_count': SavedJob.objects.filter(candidate=request.user).count(),
        'shortlisted_count': JobApplication.objects.filter(candidate=request.user, status=JobApplication.Status.SHORTLISTED).count(),
        'interviews': interviews,
        'notifications': notifications,
        'missing_details': missing_details,
        'assessment_rows': assessment_rows,
    })


def recruiter_dashboard(request):
    jobs = Job.objects.filter(recruiter=request.user)
    applications = JobApplication.objects.filter(job__recruiter=request.user)
    active_jobs = jobs.filter(status=Job.Status.ACTIVE).count()
    total_applications = applications.count()
    status_totals = dict(applications.values('status').annotate(total=Count('pk')).values_list('status', 'total'))
    application_status_chart = [
        {'label': label, 'total': status_totals.get(value, 0)}
        for value, label in JobApplication.Status.choices
    ]
    monthly_applications = [
        {'month': item['month'].strftime('%b %Y'), 'total': item['total']}
        for item in applications.annotate(month=TruncMonth('applied_at'))
        .values('month')
        .annotate(total=Count('pk'))
        .order_by('month')
    ]
    pipeline_stages = [
        {'label': 'Applied', 'count': status_totals.get(JobApplication.Status.APPLIED, 0), 'icon': 'bi-send'},
        {'label': 'Viewed', 'count': status_totals.get(JobApplication.Status.VIEWED, 0), 'icon': 'bi-eye'},
        {'label': 'Shortlisted', 'count': status_totals.get(JobApplication.Status.SHORTLISTED, 0), 'icon': 'bi-person-check'},
        {'label': 'Interview', 'count': status_totals.get(JobApplication.Status.INTERVIEW, 0), 'icon': 'bi-calendar2-check'},
        {'label': 'Selected', 'count': status_totals.get(JobApplication.Status.SELECTED, 0), 'icon': 'bi-trophy'},
    ]
    return render(request, 'dashboard/recruiter.html', {
        'jobs': jobs[:5],
        'applications': applications[:8],
        'total_jobs': jobs.count(),
        'active_jobs': active_jobs,
        'draft_jobs': jobs.filter(status=Job.Status.DRAFT).count(),
        'pending_jobs': jobs.filter(status=Job.Status.PENDING).count(),
        'closed_jobs': jobs.filter(status=Job.Status.CLOSED).count(),
        'total_applications': total_applications,
        'shortlisted_count': status_totals.get(JobApplication.Status.SHORTLISTED, 0),
        'interview_count': Interview.objects.filter(recruiter=request.user, status=Interview.Status.SCHEDULED).count(),
        'selected_count': applications.filter(status=JobApplication.Status.SELECTED).count(),
        'new_applications': applications.filter(status=JobApplication.Status.APPLIED).count(),
        'pipeline_stages': pipeline_stages,
        'application_status_chart': application_status_chart,
        'monthly_applications': monthly_applications,
        'has_application_activity': total_applications > 0,
    })


def admin_dashboard(request):
    pending_recruiter_approvals = CustomUser.objects.filter(role=CustomUser.Roles.HR, is_recruiter_verified=False).count()
    pending_companies = Company.objects.filter(is_approved=False).count()
    pending_jobs = Job.objects.filter(status=Job.Status.PENDING).count()
    status_totals = dict(JobApplication.objects.values('status').annotate(total=Count('pk')).values_list('status', 'total'))
    total_users = CustomUser.objects.count()
    total_applications = JobApplication.objects.count()
    context = {
        'total_users': total_users,
        'total_job_seekers': CustomUser.objects.filter(role=CustomUser.Roles.EMPLOYEE).count(),
        'total_recruiters': CustomUser.objects.filter(role=CustomUser.Roles.HR).count(),
        'total_companies': Company.objects.count(),
        'total_jobs': Job.objects.count(),
        'active_jobs': Job.objects.filter(status=Job.Status.ACTIVE).count(),
        'expired_jobs': Job.objects.filter(status=Job.Status.EXPIRED).count(),
        'total_applications': total_applications,
        'total_interviews': Interview.objects.count(),
        'pending_jobs': pending_jobs,
        'pending_companies': pending_companies,
        'pending_recruiter_approvals': pending_recruiter_approvals,
        'total_pending_approvals': pending_recruiter_approvals + pending_companies + pending_jobs,
        'selected_candidates': JobApplication.objects.filter(status=JobApplication.Status.SELECTED).count(),
        'rejected_candidates': JobApplication.objects.filter(status=JobApplication.Status.REJECTED).count(),
        'status_distribution': [
            {'label': label, 'total': status_totals.get(value, 0)}
            for value, label in JobApplication.Status.choices
        ],
        'monthly_users': [
            {'month': item['month'].strftime('%b %Y'), 'total': item['total']}
            for item in CustomUser.objects.annotate(month=TruncMonth('created_at'))
            .values('month')
            .annotate(total=Count('pk'))
            .order_by('month')
            if item['month'] is not None
        ],
        'has_user_activity': total_users > 0,
        'has_application_activity': total_applications > 0,
    }
    return render(request, 'dashboard/admin.html', context)


@admin_required
def admin_users(request, role=None):
    users = CustomUser.objects.select_related('recruiter_profile')
    if role in {CustomUser.Roles.EMPLOYEE, CustomUser.Roles.HR}:
        users = users.filter(role=role)
    query = request.GET.get('q', '').strip()
    if query:
        users = users.filter(Q(username__icontains=query) | Q(email__icontains=query) | Q(phone_number__icontains=query))
    page = Paginator(users.order_by('-created_at'), 25).get_page(request.GET.get('page'))
    title = 'Job Seekers' if role == CustomUser.Roles.EMPLOYEE else 'HR Users' if role == CustomUser.Roles.HR else 'Users'
    return render(request, 'dashboard/admin_users.html', {'users': page, 'page_obj': page, 'title': title})


@admin_required
def admin_hr_approvals(request):
    users = CustomUser.objects.filter(role=CustomUser.Roles.HR).select_related('recruiter_profile').filter(
        Q(is_recruiter_verified=False) | Q(recruiter_profile__is_approved=False),
    ).order_by('created_at')
    page = Paginator(users, 25).get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_hr_approvals.html', {'users': page, 'page_obj': page})


@admin_required
def admin_companies(request):
    companies = Company.objects.select_related('recruiter__user')
    status = request.GET.get('status')
    if status == 'pending':
        companies = companies.filter(is_approved=False)
    elif status == 'approved':
        companies = companies.filter(is_approved=True)
    page = Paginator(companies, 25).get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_companies.html', {'companies': page, 'page_obj': page})


@admin_required
def admin_jobs(request):
    jobs = Job.objects.select_related('company', 'recruiter')
    status = request.GET.get('status')
    if status in {value for value, _ in Job.Status.choices}:
        jobs = jobs.filter(status=status)
    query = request.GET.get('q', '').strip()
    if query:
        jobs = jobs.filter(Q(title__icontains=query) | Q(company__name__icontains=query) | Q(recruiter__email__icontains=query))
    page = Paginator(jobs, 25).get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_jobs.html', {'jobs': page, 'page_obj': page, 'statuses': Job.Status.choices})


@admin_required
def admin_applications(request):
    applications = JobApplication.objects.select_related('candidate', 'job', 'job__company')
    status = request.GET.get('status')
    if status in {value for value, _ in JobApplication.Status.choices}:
        applications = applications.filter(status=status)
    query = request.GET.get('q', '').strip()
    if query:
        applications = applications.filter(Q(candidate__email__icontains=query) | Q(candidate__username__icontains=query) | Q(job__title__icontains=query)).distinct()
    page = Paginator(applications, 25).get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_applications.html', {'applications': page, 'page_obj': page, 'statuses': JobApplication.Status.choices})


@admin_required
def admin_interviews(request):
    interviews = Interview.objects.select_related(
        'application__job__company', 'candidate', 'recruiter',
    )
    status = request.GET.get('status')
    if status in {value for value, _ in Interview.Status.choices}:
        interviews = interviews.filter(status=status)
    query = request.GET.get('q', '').strip()
    if query:
        interviews = interviews.filter(
            Q(candidate__email__icontains=query)
            | Q(candidate__username__icontains=query)
            | Q(recruiter__email__icontains=query)
            | Q(application__job__title__icontains=query)
            | Q(application__job__company__name__icontains=query)
        )
    page = Paginator(interviews, 25).get_page(request.GET.get('page'))
    return render(request, 'dashboard/admin_interviews.html', {'interviews': page, 'page_obj': page, 'statuses': Interview.Status.choices})


@admin_required
def admin_reports(request):
    status_totals = dict(JobApplication.objects.values('status').annotate(total=Count('pk')).values_list('status', 'total'))
    application_status_chart = [
        {'label': label, 'total': status_totals.get(value, 0)}
        for value, label in JobApplication.Status.choices
    ]
    monthly_applications = [
        {'month': item['month'].strftime('%b %Y'), 'total': item['total']}
        for item in JobApplication.objects.annotate(month=TruncMonth('applied_at'))
        .values('month')
        .annotate(total=Count('pk'))
        .order_by('month')
    ]
    monthly_users = [
        {'month': item['month'].strftime('%b %Y'), 'total': item['total']}
        for item in CustomUser.objects.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(total=Count('pk'))
        .order_by('month')
    ]
    return render(request, 'dashboard/admin_reports.html', {
        'total_users': CustomUser.objects.count(),
        'total_companies': Company.objects.count(),
        'total_jobs': Job.objects.count(),
        'active_jobs': Job.objects.filter(status=Job.Status.ACTIVE, is_approved=True).count(),
        'total_applications': JobApplication.objects.count(),
        'total_interviews': Interview.objects.count(),
        'application_status_chart': application_status_chart,
        'monthly_applications': monthly_applications,
        'monthly_users': monthly_users,
    })


@admin_required
def admin_contact_messages(request):
    contact_messages = ContactMessage.objects.all()
    return render(request, 'dashboard/admin_contact_messages.html', {'contact_messages': contact_messages})


def require_post(request):
    if request.method != 'POST':
        messages.error(request, 'This action must be submitted securely.')
        return False
    return True


@admin_required
def toggle_user_active(request, pk):
    if not require_post(request):
        return redirect('dashboard:admin_users')
    user = get_object_or_404(CustomUser, pk=pk)
    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])
    messages.success(request, 'User status updated.')
    return redirect('dashboard:admin_users')


@admin_required
def verify_recruiter(request, pk):
    if not require_post(request):
        return redirect('portal_admin:hr_approvals')
    user = get_object_or_404(CustomUser, pk=pk, role=CustomUser.Roles.HR)
    if not user.is_active or not user.is_email_verified:
        messages.error(request, 'The recruiter must activate the account and verify email before approval.')
        return redirect('portal_admin:hr_approvals')
    user.is_recruiter_verified = True
    user.save(update_fields=['is_recruiter_verified', 'updated_at'])
    profile, _ = RecruiterProfile.objects.get_or_create(user=user, defaults={'full_name': user.get_full_name() or user.username})
    profile.is_verified = True
    profile.is_approved = True
    profile.approved_at = timezone.now()
    profile.approved_by = request.user
    profile.save(update_fields=['is_verified', 'is_approved', 'approved_at', 'approved_by', 'updated_at'])
    messages.success(request, 'Recruiter verified.')
    return redirect('portal_admin:hr_approvals')


@admin_required
def verify_company(request, pk):
    if not require_post(request):
        return redirect('portal_admin:companies')
    company = get_object_or_404(Company, pk=pk)
    if not company.recruiter.user.is_active or not company.recruiter.user.is_email_verified or not company.recruiter.is_approved:
        messages.error(request, 'Approve the recruiter before verifying the company.')
        return redirect('portal_admin:companies')
    company.is_verified = True
    company.is_approved = True
    company.save(update_fields=['is_verified', 'is_approved', 'updated_at'])
    messages.success(request, 'Company verified.')
    return redirect('portal_admin:companies')


@admin_required
def approve_job(request, pk):
    if not require_post(request):
        return redirect('portal_admin:jobs')
    job = get_object_or_404(Job, pk=pk)
    if not job.company.is_approved:
        messages.error(request, 'Approve the company before approving its jobs.')
        return redirect('portal_admin:jobs')
    if job.is_expired:
        messages.error(request, 'Expired jobs cannot be approved. Ask the recruiter to post a new listing.')
        return redirect('portal_admin:jobs')
    job.status = Job.Status.ACTIVE
    job.is_approved = True
    job.save(update_fields=['status', 'is_approved', 'updated_at'])
    messages.success(request, 'Job approved.')
    return redirect('portal_admin:jobs')


@admin_required
def reject_job(request, pk):
    if not require_post(request):
        return redirect('portal_admin:jobs')
    job = get_object_or_404(Job, pk=pk)
    job.status = Job.Status.REJECTED
    job.is_approved = False
    job.save(update_fields=['status', 'is_approved', 'updated_at'])
    messages.success(request, 'Job rejected.')
    return redirect('portal_admin:jobs')


@admin_required
def close_job(request, pk):
    if not require_post(request):
        return redirect('portal_admin:jobs')
    job = get_object_or_404(Job, pk=pk)
    job.status = Job.Status.CLOSED
    job.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Job closed.')
    return redirect('portal_admin:jobs')


def error_404(request, exception):
    return render(request, 'errors/404.html', status=404)


def error_500(request):
    return render(request, 'errors/500.html', status=500)
