from django.urls import path

from notifications.views import contact
from accounts import views as account_views
from applications import views as application_views
from companies import views as company_views
from jobs import views as job_views
from notifications import views as notification_views
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('dashboard/', views.dashboard_home, name='home'),
    path('about/', views.about, name='about'),
    path('contact/', contact, name='contact'),
    path('faq/', views.faq, name='faq'),
    path('privacy-policy/', views.privacy, name='privacy'),
    path('terms/', views.terms, name='terms'),
    path('dashboard/admin/users/', views.admin_users, name='admin_users'),
    path('dashboard/admin/companies/', views.admin_companies, name='admin_companies'),
    path('dashboard/admin/jobs/', views.admin_jobs, name='admin_jobs'),
    path('dashboard/admin/applications/', views.admin_applications, name='admin_applications'),
    path('dashboard/admin/contact-messages/', views.admin_contact_messages, name='admin_contact_messages'),
    path('dashboard/admin/users/<int:pk>/toggle-active/', views.toggle_user_active, name='toggle_user_active'),
    path('dashboard/admin/recruiters/<int:pk>/verify/', views.verify_recruiter, name='verify_recruiter'),
    path('dashboard/admin/companies/<int:pk>/verify/', views.verify_company, name='verify_company'),
    path('dashboard/admin/jobs/<int:pk>/approve/', views.approve_job, name='approve_job'),
    path('dashboard/admin/jobs/<int:pk>/reject/', views.reject_job, name='reject_job'),
    path('dashboard/admin/jobs/<int:pk>/close/', views.close_job, name='close_job'),
]
