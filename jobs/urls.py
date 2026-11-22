from django.urls import path

from . import views

app_name = 'jobs'

urlpatterns = [
    path('', views.job_list, name='list'),
    path('saved/', views.saved_jobs, name='saved'),
    path('recruiter/', views.recruiter_jobs, name='recruiter_jobs'),
    path('new/', views.job_create, name='create'),
    path('<int:pk>/', views.job_detail, name='detail'),
    path('<int:pk>/edit/', views.job_edit, name='edit'),
    path('<int:pk>/delete/', views.job_delete, name='delete'),
    path('<int:pk>/toggle/', views.job_toggle, name='toggle'),
    path('<int:pk>/save/', views.save_job, name='save'),
    path('<int:pk>/unsave/', views.remove_saved_job, name='unsave'),
]
