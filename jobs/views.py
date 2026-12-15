from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import ProtectedError
from django.core.paginator import Paginator
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import CustomUser, RecruiterProfile
from accounts.views import role_required
from applications.forms import JobApplicationForm
from applications.models import JobApplication
from notifications.models import Notification
from .forms import JobForm, JobSearchForm
from .models import Job, SavedJob


def filtered_jobs(request):
    qs = Job.objects.select_related('company', 'category').prefetch_related('required_skills').filter(
        status=Job.Status.ACTIVE,
        is_approved=True,
        company__is_approved=True,
        application_deadline__gte=timezone.localdate(),
    )
    form = JobSearchForm(request.GET or None)
    if form.is_valid():
        cd = form.cleaned_data
        if cd.get('q'):
            query = cd['q']
            qs = qs.filter(Q(title__icontains=query) | Q(description__icontains=query) | Q(required_skills__name__icontains=query) | Q(company__name__icontains=query))
        if cd.get('skills'):
            qs = qs.filter(required_skills__name__icontains=cd['skills'])
        if cd.get('company'):
            qs = qs.filter(Q(company__name__icontains=cd['company']) | Q(company__company_name__icontains=cd['company']))
        if cd.get('category'):
            qs = qs.filter(category=cd['category'])
        if cd.get('location'):
            qs = qs.filter(location__icontains=cd['location'])
        if cd.get('min_salary') is not None:
            qs = qs.filter(max_salary__gte=cd['min_salary'])
        if cd.get('max_salary') is not None:
            qs = qs.filter(min_salary__lte=cd['max_salary'])
        if cd.get('experience') is not None:
            qs = qs.filter(min_experience__lte=cd['experience'], max_experience__gte=cd['experience'])
        if cd.get('job_type'):
            qs = qs.filter(job_type=cd['job_type'])
        if cd.get('work_mode'):
            qs = qs.filter(work_mode=cd['work_mode'])
        if cd.get('posted'):
            qs = qs.filter(created_at__gte=timezone.now() - timedelta(days=int(cd['posted'])))
        if cd.get('sort') == 'salary':
            qs = qs.order_by('-max_salary', '-created_at')
        else:
            qs = qs.order_by('-created_at')
    return qs.distinct(), form


def job_list(request):
    qs, form = filtered_jobs(request)
    paginator = Paginator(qs, 10)
    active_filters = [(key, value) for key, value in request.GET.items() if value and key != 'page']
    return render(request, 'jobs/list.html', {'jobs': paginator.get_page(request.GET.get('page')), 'form': form, 'active_filters': active_filters})


def job_detail(request, pk):
    job = get_object_or_404(
        Job.objects.select_related('company'),
        pk=pk,
        status=Job.Status.ACTIVE,
        is_approved=True,
        company__is_approved=True,
        application_deadline__gte=timezone.localdate(),
    )
    job.mark_expired_if_needed()
    Job.objects.filter(pk=job.pk).update(view_count=F('view_count') + 1)
    has_applied = request.user.is_authenticated and JobApplication.objects.filter(candidate=request.user, job=job).exists()
    is_saved = request.user.is_authenticated and SavedJob.objects.filter(candidate=request.user, job=job).exists()
    similar_jobs = Job.objects.filter(
        status=Job.Status.ACTIVE,
        is_approved=True,
        company__is_approved=True,
        application_deadline__gte=timezone.localdate(),
    ).exclude(pk=job.pk)
    if job.category_id:
        similar_jobs = similar_jobs.filter(category=job.category)
    else:
        similar_jobs = similar_jobs.filter(location__icontains=job.location[:30])
    return render(request, 'jobs/detail.html', {'job': job, 'has_applied': has_applied, 'is_saved': is_saved, 'similar_jobs': similar_jobs[:3]})


@role_required(CustomUser.Roles.HR)
def recruiter_jobs(request):
    jobs = Job.objects.filter(recruiter=request.user).select_related('company')
    return render(request, 'jobs/recruiter_jobs.html', {'jobs': jobs})


@role_required(CustomUser.Roles.HR)
def job_create(request):
    profile, _ = RecruiterProfile.objects.get_or_create(user=request.user, defaults={'full_name': request.user.get_full_name() or request.user.username})
    if not request.user.is_recruiter_verified or not profile.is_approved:
        messages.error(request, 'Your HR account must be approved before posting jobs.')
        return redirect('hr:approval_pending')
    company = getattr(profile, 'company', None)
    if not company:
        messages.error(request, 'Create a company profile before posting a job.')
        return redirect('companies:manage')
    form = JobForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        job = form.save(commit=False)
        job.company = company
        job.recruiter = request.user
        if job.status != Job.Status.DRAFT:
            job.status = Job.Status.PENDING
        job.is_approved = False
        job.is_featured = False
        job.save()
        form.save_m2m()
        messages.success(request, 'Job saved successfully.')
        return redirect('jobs:recruiter_jobs')
    return render(request, 'jobs/form.html', {'form': form, 'title': 'Post a Job'})


@role_required(CustomUser.Roles.HR)
def job_edit(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    form = JobForm(request.POST or None, instance=job)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Job updated.')
        return redirect('jobs:recruiter_jobs')
    return render(request, 'jobs/form.html', {'form': form, 'title': 'Edit Job'})


@role_required(CustomUser.Roles.HR)
def job_delete(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    if request.method == 'POST':
        try:
            job.delete()
        except ProtectedError:
            messages.error(request, 'This job has assessment records and cannot be deleted. Close the job to preserve them.')
            return redirect('jobs:recruiter_jobs')
        messages.success(request, 'Job deleted.')
        return redirect('jobs:recruiter_jobs')
    return render(request, 'confirm.html', {'object': job, 'action': 'delete'})


@role_required(CustomUser.Roles.HR)
def job_toggle(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    if request.method != 'POST':
        messages.error(request, 'Job status changes must be submitted securely.')
        return redirect('jobs:recruiter_jobs')
    job.status = Job.Status.CLOSED if job.status == Job.Status.ACTIVE else Job.Status.PENDING
    if job.status == Job.Status.PENDING:
        job.is_approved = False
    job.save(update_fields=['status', 'updated_at'])
    messages.success(request, 'Job status updated.')
    return redirect('jobs:recruiter_jobs')


@role_required(CustomUser.Roles.EMPLOYEE)
def save_job(request, pk):
    if request.method != 'POST':
        return redirect('jobs:detail', pk=pk)
    job = get_object_or_404(Job, pk=pk)
    saved, created = SavedJob.objects.get_or_create(candidate=request.user, job=job)
    messages.success(request, 'Job saved.' if created else 'This job is already saved.')
    return redirect('jobs:detail', pk=pk)


@role_required(CustomUser.Roles.EMPLOYEE)
def remove_saved_job(request, pk):
    if request.method != 'POST':
        return redirect('jobs:saved')
    SavedJob.objects.filter(candidate=request.user, job_id=pk).delete()
    messages.success(request, 'Saved job removed.')
    return redirect('jobs:saved')


@role_required(CustomUser.Roles.EMPLOYEE)
def saved_jobs(request):
    saved = SavedJob.objects.filter(candidate=request.user).select_related('job', 'job__company')
    return render(request, 'jobs/saved.html', {'saved_jobs': saved})


def recommended_jobs_for(user):
    if not user.is_authenticated or not user.is_job_seeker:
        return Job.objects.none()
    profile = user.jobseeker_profile
    qs = Job.objects.filter(
        status=Job.Status.ACTIVE,
        is_approved=True,
        company__is_approved=True,
        application_deadline__gte=timezone.localdate(),
    ).select_related('company').prefetch_related('required_skills')
    filters = Q()
    for skill in profile.skill_names():
        filters |= Q(required_skills__name__icontains=skill)
        filters |= Q(title__icontains=skill)
        filters |= Q(description__icontains=skill)
    for location in {profile.preferred_job_location, profile.preferred_location, profile.city}:
        if location:
            filters |= Q(location__icontains=location)
    if profile.preferred_job_type:
        filters |= Q(job_type=profile.preferred_job_type)
    if profile.preferred_work_mode:
        filters |= Q(work_mode=profile.preferred_work_mode)
    if profile.professional_title:
        filters |= Q(title__icontains=profile.professional_title)
    if not filters:
        return qs.none()
    return qs.filter(filters).distinct()[:8]


def match_percentage(profile, job):
    total = 3
    score = 0
    if profile.preferred_job_location and profile.preferred_job_location.lower() in job.location.lower():
        score += 1
    if profile.preferred_job_type == job.job_type:
        score += 1
    candidate_skills = {name.lower() for name in profile.skill_names()}
    job_skills = {name.lower() for name in job.required_skills.values_list('name', flat=True)}
    if candidate_skills and job_skills and candidate_skills.intersection(job_skills):
        score += 1
    return round((score / total) * 100)
