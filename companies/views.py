from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.models import CustomUser, RecruiterProfile
from accounts.views import role_required
from .forms import CompanyForm
from .models import Company


def company_list(request):
    companies = Company.objects.filter(is_approved=True).order_by('name')
    paginator = Paginator(companies, 12)
    return render(request, 'companies/list.html', {'companies': paginator.get_page(request.GET.get('page'))})


def company_detail(request, pk):
    company = get_object_or_404(Company, pk=pk, is_approved=True)
    active_jobs = company.jobs.filter(
        status='active',
        is_approved=True,
        application_deadline__gte=timezone.localdate(),
    )
    return render(request, 'companies/detail.html', {'company': company, 'active_jobs': active_jobs})


@role_required(CustomUser.Roles.HR)
def company_manage(request):
    profile, _ = RecruiterProfile.objects.get_or_create(user=request.user, defaults={'full_name': request.user.get_full_name() or request.user.username})
    company = getattr(profile, 'company', None)
    form = CompanyForm(request.POST or None, request.FILES or None, instance=company)
    if request.method == 'POST' and form.is_valid():
        company = form.save(commit=False)
        company.recruiter = profile
        company.save()
        messages.success(request, 'Company profile saved. Admin approval may be required before public listing.')
        return redirect('companies:manage')
    return render(request, 'companies/manage.html', {'form': form, 'company': company})
