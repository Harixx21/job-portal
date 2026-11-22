from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('jobs', views.JobViewSet, basename='api-jobs')
router.register('applications', views.ApplicationViewSet, basename='api-applications')
router.register('saved-jobs', views.SavedJobViewSet, basename='api-saved-jobs')
router.register('notifications', views.NotificationViewSet, basename='api-notifications')
router.register('interviews', views.InterviewViewSet, basename='api-interviews')
router.register('hr/jobs', views.HRJobViewSet, basename='api-hr-jobs')
router.register('hr/applicants', views.HRApplicantViewSet, basename='api-hr-applicants')
router.register('hr/interviews', views.HRInterviewViewSet, basename='api-hr-interviews')
router.register('admin/users', views.AdminUserViewSet, basename='api-admin-users')
router.register('admin/hrs', views.AdminHRViewSet, basename='api-admin-hrs')
router.register('admin/companies', views.AdminCompanyViewSet, basename='api-admin-companies')
router.register('admin/jobs', views.AdminJobViewSet, basename='api-admin-jobs')
router.register('admin/applications', views.AdminApplicationViewSet, basename='api-admin-applications')
router.register('admin/interviews', views.AdminInterviewViewSet, basename='api-admin-interviews')

urlpatterns = [
    path('auth/login/', views.LoginView.as_view(), name='api-login'),
    path('auth/register/', views.RegisterView.as_view(), name='api-register'),
    path('auth/verify-email/', views.VerifyEmailView.as_view(), name='api-verify-email'),
    path('auth/otp/resend/', views.ResendOTPView.as_view(), name='api-otp-resend'),
    path('auth/refresh/', views.TokenRefreshView.as_view(), name='api-token-refresh'),
    path('auth/logout/', views.LogoutView.as_view(), name='api-logout'),
    path('auth/password/change/', views.PasswordChangeView.as_view(), name='api-password-change'),
    path('auth/password/reset/', views.PasswordResetView.as_view(), name='api-password-reset'),
    path('auth/password/reset/confirm/', views.PasswordResetConfirmView.as_view(), name='api-password-reset-confirm'),
    path('me/', views.MeView.as_view(), name='api-me'),
    path('profile/', views.ProfileView.as_view(), name='api-profile'),
    path('profile/resume/', views.ResumeView.as_view(), name='api-resume'),
    path('profile/resume/download/', views.ResumeDownloadView.as_view(), name='api-resume-download'),
    path('profile/skills/', views.SkillListView.as_view(), name='api-skills'),
    path('profile/skills/<int:pk>/', views.SkillDetailView.as_view(), name='api-skill-detail'),
    path('profile/education/', views.EducationListView.as_view(), name='api-education'),
    path('profile/education/<int:pk>/', views.EducationDetailView.as_view(), name='api-education-detail'),
    path('profile/experience/', views.ExperienceListView.as_view(), name='api-experience'),
    path('profile/experience/<int:pk>/', views.ExperienceDetailView.as_view(), name='api-experience-detail'),
    path('hr/profile/', views.HRProfileView.as_view(), name='api-hr-profile'),
    path('hr/company/', views.HRCompanyView.as_view(), name='api-hr-company'),
    path('hr/dashboard/', views.HRDashboardView.as_view(), name='api-hr-dashboard'),
    path('admin/dashboard/', views.AdminDashboardView.as_view(), name='api-admin-dashboard'),
    path('admin/reports/', views.AdminReportsView.as_view(), name='api-admin-reports'),
    path('', include(router.urls)),
]
