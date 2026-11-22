from django.urls import path

from accounts import views as account_views
from applications import views as application_views
from companies import views as company_views
from jobs import views as job_views
from notifications import views as notification_views
from dashboard import views as dashboard_views

app_name = 'hr'

urlpatterns = [
    path('dashboard/', dashboard_views.hr_dashboard, name='dashboard'),
    path('approval-pending/', dashboard_views.hr_approval_pending, name='approval_pending'),
    path('profile/', account_views.recruiter_profile, name='profile'),
    path('company/', company_views.company_manage, name='company'),
    path('jobs/', job_views.recruiter_jobs, name='jobs'),
    path('jobs/create/', job_views.job_create, name='jobs_create'),
    path('applicants/', application_views.recruiter_applicants, name='applicants'),
    path('interviews/', application_views.recruiter_interviews, name='interviews'),
    path('notifications/', notification_views.notification_list, name='notifications'),
]
