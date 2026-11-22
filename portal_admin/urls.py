from django.urls import path

from accounts.models import CustomUser
from dashboard import views

app_name = 'portal_admin'

urlpatterns = [
    path('dashboard/', views.portal_admin_dashboard, name='dashboard'),
    path('employees/', views.admin_users, {'role': CustomUser.Roles.EMPLOYEE}, name='employees'),
    path('hr-users/', views.admin_users, {'role': CustomUser.Roles.HR}, name='hr_users'),
    path('hr-approvals/', views.admin_hr_approvals, name='hr_approvals'),
    path('companies/', views.admin_companies, name='companies'),
    path('jobs/', views.admin_jobs, name='jobs'),
    path('applications/', views.admin_applications, name='applications'),
    path('interviews/', views.admin_interviews, name='interviews'),
    path('reports/', views.admin_reports, name='reports'),
]
