from django.urls import path

from . import views

app_name = 'applications'

urlpatterns = [
    path('', views.my_applications, name='mine'),
    path('apply/<int:job_id>/', views.apply_job, name='apply'),
    path('<int:pk>/withdraw/', views.withdraw_application, name='withdraw'),
    path('job/<int:job_id>/applicants/', views.job_applicants, name='applicants'),
    path('<int:pk>/resume/', views.download_application_resume, name='download_resume'),
    path('<int:pk>/', views.application_detail, name='detail'),
    path('<int:application_id>/interviews/new/', views.schedule_interview, name='schedule_interview'),
    path('<int:application_id>/interviews/<int:pk>/edit/', views.schedule_interview, name='edit_interview'),
    path('interviews/', views.my_interviews, name='interviews'),
    path('interviews/<int:pk>/<str:status>/', views.update_interview_status, name='interview_status'),
]
