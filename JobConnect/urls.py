"""
URL configuration for JobConnect project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/4.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from accounts import views as account_views
from dashboard import views as dashboard_views

urlpatterns = [
    path('api/v1/', include('api.urls')),
    path('api/v1/schema/', __import__('drf_spectacular.views', fromlist=['SpectacularAPIView']).SpectacularAPIView.as_view(), name='api-schema'),
    path('api/v1/docs/', __import__('drf_spectacular.views', fromlist=['SpectacularSwaggerView']).SpectacularSwaggerView.as_view(url_name='api-schema'), name='api-docs'),
    path('admin/', admin.site.urls),
    path('', dashboard_views.home, name='home'),
    path('employee/', include('employee.urls')),
    path('hr/', include('hr.urls')),
    path('portal-admin/', include('portal_admin.urls')),
    path('', include('dashboard.urls')),
    path('accounts/', include('accounts.urls')),
    path('jobs/', include('jobs.urls')),
    path('companies/', include('companies.urls')),
    path('applications/', include('applications.urls')),
    path('assessments/', include('assessments.urls')),
    path('notifications/', include('notifications.urls')),
    path('media/resumes/<path:filename>', account_views.deny_public_resume_media, name='deny_public_profile_resume_media'),
    path('media/applications/resumes/<path:filename>', account_views.deny_public_resume_media, name='deny_public_application_resume_media'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = 'dashboard.views.error_404'
handler500 = 'dashboard.views.error_500'
