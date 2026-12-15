from django.urls import path

from . import views

app_name = 'assessments'

urlpatterns = [
    path('hr/', views.hr_test_list, name='hr_list'),
    path('hr/new/', views.hr_test_edit, name='hr_new'),
    path('hr/<int:test_id>/edit/', views.hr_test_edit, name='hr_edit'),
    path('hr/<int:test_id>/publish/', views.hr_test_publish, name='hr_publish'),
    path('hr/<int:test_id>/retakes/', views.hr_test_retakes, name='hr_retakes'),
    path('hr/<int:test_id>/delete/', views.hr_test_delete, name='hr_delete'),
    path('hr/results/', views.hr_results, name='hr_results'),
    path('employee/', views.employee_test_list, name='employee_list'),
    path('employee/<int:application_id>/<int:test_id>/', views.employee_test_detail, name='employee_detail'),
    path('employee/<int:application_id>/<int:test_id>/start/', views.employee_test_start, name='employee_start'),
    path('attempt/<int:attempt_id>/', views.employee_test_take, name='employee_take'),
    path('attempt/<int:attempt_id>/result/', views.employee_test_result, name='employee_result'),
]
