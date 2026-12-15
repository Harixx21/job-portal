from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import EmailMessage, send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from accounts.models import CustomUser, JobSeekerProfile
from accounts.rate_limits import rate_limit
from accounts.views import approved_hr_required, is_approved_hr, role_required
from jobs.models import Job
from notifications.models import Conversation, Notification
from .forms import ApplicationStatusForm, InterviewForm, JobApplicationForm
from .models import Interview, JobApplication


def send_application_emails(application):
    profile = application.candidate.jobseeker_profile
    recruiter_body = (
        f'New application for {application.job.title}\n\n'
        f'Candidate: {profile.full_name}\n'
        f'Email: {application.candidate.email}\n'
        f'Phone: {profile.phone_number or application.candidate.phone_number}\n'
        f'Title: {profile.professional_title}\n'
        f'Qualification: {profile.qualification}\n'
        f'Experience: {profile.experience_years or profile.total_experience or 0} years\n'
        f'Location: {profile.city or profile.preferred_job_location or profile.preferred_location}\n'
        f'Skills: {", ".join(profile.skill_names())}\n\n'
        f'Cover letter:\n{application.cover_letter or "Not provided"}'
    )
    recruiter_email = EmailMessage('New application received', recruiter_body, None, [application.job.contact_email])
    if application.resume and application.resume.name and application.resume.storage.exists(application.resume.name):
        with application.resume.storage.open(application.resume.name, 'rb') as resume_file:
            recruiter_email.attach(application.resume.name.rsplit('/', 1)[-1], resume_file.read(), 'application/octet-stream')
    recruiter_email.send(fail_silently=True)
    send_mail(
        'Application submitted',
        f'Your application for {application.job.title} was submitted.',
        None,
        [application.candidate.email],
        fail_silently=True,
    )


@rate_limit('job-application', 20, 3600, lambda request, args, kwargs: getattr(request.user, 'pk', None), identity_limit=5)
@role_required(CustomUser.Roles.EMPLOYEE)
def apply_job(request, job_id):
    job = get_object_or_404(Job, pk=job_id, is_approved=True, company__is_approved=True)
    job.mark_expired_if_needed()
    if job.status != Job.Status.ACTIVE or job.is_expired:
        messages.error(request, 'This job is not accepting applications.')
        return redirect('jobs:detail', pk=job.pk)
    profile, _ = JobSeekerProfile.objects.get_or_create(
        user=request.user,
        defaults={'full_name': request.user.get_full_name() or request.user.username},
    )
    profile_resume = getattr(profile, 'resume', None)
    has_profile_resume = bool(profile_resume and profile_resume.name and profile_resume.storage.exists(profile_resume.name))
    if not (profile.full_name or request.user.get_full_name() or request.user.username):
        messages.error(request, 'Add your name before applying.')
        return redirect('accounts:jobseeker_profile')
    if request.method == 'POST' and not (has_profile_resume or request.FILES.get('resume')):
        messages.error(request, 'Complete your basic profile and upload a resume before applying.')
        return redirect('accounts:jobseeker_profile')
    if JobApplication.objects.filter(candidate=request.user, job=job).exists():
        messages.error(request, 'You have already applied for this job.')
        return redirect('jobs:detail', pk=job.pk)
    initial = {}
    if has_profile_resume:
        initial['resume'] = profile_resume
    form = JobApplicationForm(request.POST or None, request.FILES or None, initial=initial)
    if has_profile_resume:
        form.fields['resume'].required = False
    if request.method == 'POST' and form.is_valid():
        application = form.save(commit=False)
        application.candidate = request.user
        application.job = job
        if not application.resume and profile_resume:
            application.resume = profile_resume
        application.save()
        Conversation.objects.create(application=application, recruiter=job.recruiter, candidate=request.user)
        Notification.objects.create(user=job.recruiter, title='New application received', message=f'{request.user.email} applied for {job.title}.', notification_type=Notification.Types.APPLICATION, related_url=f'/applications/{application.pk}/')
        Notification.objects.create(user=request.user, title='Application submitted', message=f'Your application for {job.title} was submitted.', notification_type=Notification.Types.APPLICATION, related_url=f'/applications/{application.pk}/')
        send_application_emails(application)
        messages.success(request, 'Application submitted.')
        return redirect('applications:detail', pk=application.pk)
    return render(request, 'applications/apply.html', {'form': form, 'job': job})


@role_required(CustomUser.Roles.EMPLOYEE)
def my_applications(request):
    applications = JobApplication.objects.filter(candidate=request.user).select_related('job', 'job__company')
    return render(request, 'applications/mine.html', {'applications': applications})


@role_required(CustomUser.Roles.EMPLOYEE)
def withdraw_application(request, pk):
    application = get_object_or_404(JobApplication, pk=pk, candidate=request.user)
    if request.method != 'POST':
        messages.error(request, 'Withdraw requests must be submitted securely.')
        return redirect('applications:mine')
    if application.status in {JobApplication.Status.SELECTED, JobApplication.Status.REJECTED, JobApplication.Status.WITHDRAWN}:
        messages.error(request, 'This application cannot be withdrawn.')
        return redirect('applications:mine')
    application.status = JobApplication.Status.WITHDRAWN
    application.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Application withdrawn.')
    return redirect('applications:mine')


@approved_hr_required
def job_applicants(request, job_id):
    job = get_object_or_404(Job, pk=job_id, recruiter=request.user)
    applications = job.applications.select_related('candidate', 'candidate__jobseeker_profile', 'job__company')
    q = request.GET.get('q')
    status = request.GET.get('status')
    if q:
        applications = applications.filter(
            Q(candidate__email__icontains=q)
            | Q(candidate__jobseeker_profile__full_name__icontains=q)
            | Q(candidate__jobseeker_profile__professional_title__icontains=q)
            | Q(candidate__jobseeker_profile__skills__name__icontains=q)
        ).distinct()
    valid_statuses = {value for value, _ in JobApplication.Status.choices}
    if status in valid_statuses:
        applications = applications.filter(status=status)
    assessment_status = request.GET.get('assessment_status', '')
    valid_assessment_statuses = {value for value, _ in JobApplication.AssessmentStatus.choices}
    if assessment_status in valid_assessment_statuses:
        applications = applications.filter(assessment_status=assessment_status)
    page = Paginator(applications, 20).get_page(request.GET.get('page'))
    return render(request, 'applications/applicants.html', {
        'job': job,
        'applications': page,
        'page_obj': page,
        'statuses': JobApplication.Status.choices,
        'assessment_statuses': JobApplication.AssessmentStatus.choices,
    })


@approved_hr_required
def recruiter_applicants(request):
    applications = JobApplication.objects.filter(job__recruiter=request.user).select_related(
        'candidate', 'candidate__jobseeker_profile', 'job__company',
    ).prefetch_related('candidate__jobseeker_profile__skills')
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    job_id = request.GET.get('job', '')
    if query:
        applications = applications.filter(
            Q(candidate__email__icontains=query)
            | Q(candidate__username__icontains=query)
            | Q(candidate__jobseeker_profile__full_name__icontains=query)
            | Q(candidate__jobseeker_profile__professional_title__icontains=query)
            | Q(candidate__jobseeker_profile__skills__name__icontains=query)
            | Q(job__title__icontains=query)
            | Q(job__company__name__icontains=query)
        ).distinct()
    valid_statuses = {value for value, _ in JobApplication.Status.choices}
    if status in valid_statuses:
        applications = applications.filter(status=status)
    assessment_status = request.GET.get('assessment_status', '')
    valid_assessment_statuses = {value for value, _ in JobApplication.AssessmentStatus.choices}
    if assessment_status in valid_assessment_statuses:
        applications = applications.filter(assessment_status=assessment_status)
    jobs = Job.objects.filter(recruiter=request.user).order_by('title')
    if job_id.isdigit():
        applications = applications.filter(job_id=job_id)
    page = Paginator(applications, 20).get_page(request.GET.get('page'))
    return render(request, 'applications/recruiter_applicants.html', {
        'applications': page,
        'page_obj': page,
        'jobs': jobs,
        'statuses': JobApplication.Status.choices,
        'assessment_statuses': JobApplication.AssessmentStatus.choices,
    })


@approved_hr_required
def recruiter_interviews(request):
    interviews = Interview.objects.filter(recruiter=request.user).select_related(
        'application__job__company', 'candidate', 'candidate__jobseeker_profile',
    )
    query = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    valid_statuses = {value for value, _ in Interview.Status.choices}
    if query:
        interviews = interviews.filter(
            Q(candidate__email__icontains=query)
            | Q(candidate__jobseeker_profile__full_name__icontains=query)
            | Q(application__job__title__icontains=query)
            | Q(application__job__company__name__icontains=query)
        )
    if status in valid_statuses:
        interviews = interviews.filter(status=status)
    page = Paginator(interviews, 20).get_page(request.GET.get('page'))
    return render(request, 'applications/recruiter_interviews.html', {
        'interviews': page,
        'page_obj': page,
        'statuses': Interview.Status.choices,
    })


@login_required
def application_detail(request, pk):
    application = get_object_or_404(JobApplication.objects.select_related('candidate', 'job'), pk=pk)
    is_owner_candidate = request.user == application.candidate
    is_owner_recruiter = request.user == application.job.recruiter
    is_approved_owner_recruiter = is_owner_recruiter and is_approved_hr(request.user)
    if not (is_owner_candidate or is_approved_owner_recruiter or request.user.is_platform_admin):
        if is_owner_recruiter:
            messages.error(request, 'Your HR account must be approved before accessing candidate records.')
            return redirect('hr:approval_pending')
        messages.error(request, 'You cannot access that application.')
        return redirect('dashboard:home')
    if is_approved_owner_recruiter and application.status == JobApplication.Status.APPLIED:
        application.status = JobApplication.Status.VIEWED
        application.save(update_fields=['status', 'updated_at'])
    form = ApplicationStatusForm(request.POST or None, instance=application)
    if request.method == 'POST' and not is_approved_owner_recruiter:
        messages.error(request, 'Only the recruiter for this job can update application status.')
        return redirect('applications:detail', pk=pk)
    if request.method == 'POST' and form.is_valid():
        app = form.save()
        Notification.objects.create(user=app.candidate, title='Application status updated', message=f'{app.job.title}: {app.get_status_display()}', notification_type=Notification.Types.STATUS, related_url=f'/applications/{app.pk}/')
        send_mail('Application status updated', f'Your application for {app.job.title} is now {app.get_status_display()}.', None, [app.candidate.email], fail_silently=True)
        messages.success(request, 'Application updated.')
        return redirect('applications:detail', pk=pk)
    return render(request, 'applications/detail.html', {
        'application': application,
        'form': form,
        'can_update': is_approved_owner_recruiter,
    })


@login_required
@rate_limit('application-resume-download', 60, 3600, lambda request, args, kwargs: request.user.pk, methods=('GET',))
def download_application_resume(request, pk):
    application = get_object_or_404(
        JobApplication.objects.select_related('job'),
        pk=pk,
    )
    permitted = (
        request.user == application.candidate
        or (
            request.user == application.job.recruiter
            and is_approved_hr(request.user)
        )
        or request.user.is_platform_admin
    )
    if not permitted:
        raise Http404
    if not application.resume or not application.resume.name:
        raise Http404
    try:
        resume = application.resume.open('rb')
    except FileNotFoundError as error:
        raise Http404 from error
    filename = application.resume.name.rsplit('/', 1)[-1]
    return FileResponse(resume, as_attachment=True, filename=filename)


@approved_hr_required
def schedule_interview(request, application_id, pk=None):
    application = get_object_or_404(JobApplication, pk=application_id, job__recruiter=request.user)
    interview = get_object_or_404(Interview, pk=pk, application=application, recruiter=request.user) if pk else None
    form = InterviewForm(request.POST or None, instance=interview)
    if request.method == 'POST' and form.is_valid():
        item = form.save(commit=False)
        item.application = application
        item.recruiter = request.user
        item.candidate = application.candidate
        item.save()
        application.status = JobApplication.Status.INTERVIEW
        application.interview_date = item.interview_date
        application.interview_time = item.interview_time
        application.interview_mode = item.interview_mode
        application.interview_link = item.meeting_link
        application.save(update_fields=['status', 'interview_date', 'interview_time', 'interview_mode', 'interview_link', 'updated_at'])
        Notification.objects.create(user=application.candidate, title='Interview scheduled', message=f'Interview for {application.job.title} is scheduled.', notification_type=Notification.Types.INTERVIEW, related_url='/applications/interviews/')
        Notification.objects.create(user=request.user, title='Interview confirmed', message=f'Interview scheduled with {application.candidate.email}.', notification_type=Notification.Types.INTERVIEW, related_url=f'/applications/{application.pk}/')
        messages.success(request, 'Interview saved and candidate notified.')
        return redirect('applications:detail', pk=application.pk)
    return render(request, 'applications/interview_form.html', {'form': form, 'application': application, 'title': 'Schedule Interview'})


@approved_hr_required
def update_interview_status(request, pk, status):
    interview = get_object_or_404(Interview, pk=pk, recruiter=request.user)
    allowed = {choice[0] for choice in Interview.Status.choices}
    if request.method != 'POST' or status not in allowed:
        messages.error(request, 'Invalid interview action.')
        return redirect('applications:detail', pk=interview.application.pk)
    interview.status = status
    interview.save(update_fields=['status', 'updated_at'])
    Notification.objects.create(user=interview.candidate, title='Interview updated', message=f'Interview status is now {interview.get_status_display()}.', notification_type=Notification.Types.INTERVIEW, related_url='/applications/interviews/')
    messages.success(request, 'Interview status updated.')
    return redirect('applications:detail', pk=interview.application.pk)


@role_required(CustomUser.Roles.EMPLOYEE)
def my_interviews(request):
    interviews = Interview.objects.filter(candidate=request.user).select_related('application', 'application__job')
    return render(request, 'applications/interviews.html', {'interviews': interviews})
