from django.urls import path

from accounts import views as account_views
from applications import views as application_views
from jobs import views as job_views
from notifications import views as notification_views
from dashboard import views as dashboard_views

app_name = 'employee'

urlpatterns = [
    path('dashboard/', dashboard_views.employee_dashboard, name='dashboard'),
    path('profile/', account_views.jobseeker_profile, name='profile'),
    path('profile/edit/', account_views.jobseeker_profile, name='profile_edit'),
    path('jobs/', job_views.job_list, name='jobs'),
    path('saved-jobs/', job_views.saved_jobs, name='saved_jobs'),
    path('applications/', application_views.my_applications, name='applications'),
    path('interviews/', application_views.my_interviews, name='interviews'),
    path('notifications/', notification_views.notification_list, name='notifications'),
]
