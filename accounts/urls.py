from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.RoleLoginView.as_view(), name='login'),
    path('logout/', views.UserLogoutView.as_view(), name='logout'),
    path('register/', views.register, name='register'),
    path('register/employee/', views.register_jobseeker, name='register_employee'),
    path('register/hr/', views.register_recruiter, name='register_hr'),
    path('register/verify/<int:user_id>/', views.verify_registration_otp, name='verify_registration_otp'),
    path('register/verify/<int:user_id>/resend/', views.resend_registration_otp, name='resend_registration_otp'),
    path('register/job-seeker/', views.register_jobseeker, name='register_jobseeker'),
    path('register/recruiter/', views.register_recruiter, name='register_recruiter'),
    path('verify-email/', views.verify_email, name='verify_email'),
    path('password-reset/', views.UserPasswordResetView.as_view(), name='password_reset'),
    path('password-reset/<uidb64>/<token>/', views.UserPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('password-reset/complete/', views.password_reset_complete, name='password_reset_complete'),
    path('password-change/', views.UserPasswordChangeView.as_view(), name='password_change'),
    path('profile/job-seeker/', views.jobseeker_profile, name='jobseeker_profile'),
    path('profile/<int:profile_id>/resume/', views.download_profile_resume, name='download_profile_resume'),
    path('profile/recruiter/', views.recruiter_profile, name='recruiter_profile'),
    path('profile/items/<str:item_type>/new/', views.profile_item_form, name='profile_item_new'),
    path('profile/items/<str:item_type>/<int:pk>/edit/', views.profile_item_form, name='profile_item_edit'),
    path('profile/items/<str:item_type>/<int:pk>/delete/', views.profile_item_delete, name='profile_item_delete'),
]
