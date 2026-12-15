from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.contrib.auth.models import AnonymousUser
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from redis.exceptions import ConnectionError as RedisConnectionError
from rest_framework.test import APIRequestFactory, APITestCase

from api.throttling import AnonRateThrottle, RateLimitStoreUnavailable
from accounts.models import CustomUser, JobSeekerProfile, RecruiterProfile, Skill
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job, SavedJob
from notifications.models import Notification


class APITestBase(APITestCase):
    @classmethod
    def setUpClass(cls):
        cls._media_tmp = TemporaryDirectory(prefix='jobconnect-api-tests-')
        cls._media_settings = override_settings(
            MEDIA_ROOT=Path(cls._media_tmp.name) / 'media',
            PRIVATE_MEDIA_ROOT=Path(cls._media_tmp.name) / 'private-media',
        )
        cls._media_settings.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        try:
            super().tearDownClass()
        finally:
            cls._media_settings.disable()
            cls._media_tmp.cleanup()

    def setUp(self):
        cache.clear()
        self.candidate = CustomUser.objects.create_user(username='candidate', email='c@example.test', password='StrongPass!123', role='employee', is_email_verified=True)
        self.profile = JobSeekerProfile.objects.create(user=self.candidate, full_name='Candidate Person')
        self.hr = CustomUser.objects.create_user(username='hr', email='hr@example.test', password='StrongPass!123', role='hr', is_email_verified=True, is_recruiter_verified=True)
        self.hr_profile = RecruiterProfile.objects.create(user=self.hr, full_name='HR Person', is_approved=True)
        self.company = Company.objects.create(recruiter=self.hr_profile, name='Example Ltd', description='Company', city='Pune', country='India', is_approved=True)
        self.job = Job.objects.create(company=self.company, recruiter=self.hr, title='Engineer', description='Build things', job_type='full_time', work_mode='remote', location='Pune', application_deadline=timezone.localdate()+timedelta(days=14), contact_email='jobs@example.test', status='active', is_approved=True)
        self.admin = CustomUser.objects.create_user(username='admin', email='a@example.test', password='StrongPass!123', role='admin', is_staff=True, is_email_verified=True)

    def auth(self, user):
        self.client.force_authenticate(user=user)


class AuthenticationAPITests(APITestBase):
    def test_api_rate_limiting_fails_closed_when_redis_is_unavailable(self):
        request = APIRequestFactory().get('/api/v1/jobs/')
        request.user = AnonymousUser()
        throttle = AnonRateThrottle()
        with patch.object(
            throttle.cache,
            'get',
            side_effect=RedisConnectionError('cache unavailable'),
        ):
            with self.assertRaises(RateLimitStoreUnavailable) as error:
                throttle.allow_request(request, None)
        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(
            str(error.exception.detail),
            'Request protection is temporarily unavailable.',
        )

    @patch('api.views.send_registration_otp')
    def test_register_sets_server_controlled_role_and_never_returns_otp(self, send_otp):
        response = self.client.post('/api/v1/auth/register/', {'username': 'newuser', 'email': 'new@example.test', 'password': 'SafePass!123', 'role': 'employee'}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertNotIn('code', response.data)
        user = CustomUser.objects.get(username='newuser')
        self.assertEqual(user.role, 'employee')
        self.assertFalse(user.is_active)
        send_otp.assert_called_once_with(user)

    @patch('api.views.send_registration_otp')
    def test_register_rejects_platform_admin_role(self, send_otp):
        response = self.client.post('/api/v1/auth/register/', {'username': 'baduser', 'email': 'bad@example.test', 'password': 'SafePass!123', 'role': 'admin'}, format='json')
        self.assertEqual(response.status_code, 400)
        send_otp.assert_not_called()

    def test_login_requires_verified_active_user_and_returns_short_lived_jwt_pair(self):
        response = self.client.post('/api/v1/auth/login/', {'username': 'candidate', 'password': 'StrongPass!123'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('access', response.data)
        self.assertNotIn('password', response.data['user'])
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + response.data['access'])
        self.assertEqual(self.client.get('/api/v1/me/').status_code, 200)
        self.client.credentials()
        invalid = self.client.post('/api/v1/auth/login/', {'username': 'candidate', 'password': 'wrong'}, format='json')
        self.assertEqual(invalid.status_code, 401)
        inactive = CustomUser.objects.create_user(username='inactive', email='i@example.test', password='StrongPass!123', is_active=False)
        response = self.client.post('/api/v1/auth/login/', {'username': inactive.username, 'password': 'StrongPass!123'}, format='json')
        self.assertEqual(response.status_code, 401)

    def test_invalid_jwt_and_missing_auth_are_rejected(self):
        self.assertEqual(self.client.get('/api/v1/me/').status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer invalid.token.value')
        self.assertEqual(self.client.get('/api/v1/me/').status_code, 401)
        from rest_framework_simplejwt.tokens import AccessToken
        expired = AccessToken.for_user(self.candidate)
        expired.set_exp(lifetime=timedelta(seconds=-1))
        self.client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(expired))
        self.assertEqual(self.client.get('/api/v1/me/').status_code, 401)

    @patch('api.views.token_blacklist_storage_ready', return_value=False)
    def test_login_fails_closed_until_revocation_tables_are_migrated(self, _ready):
        response = self.client.post('/api/v1/auth/login/', {'username':'candidate','password':'StrongPass!123'}, format='json')
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('access', response.data)

    def test_login_scope_is_rate_limited(self):
        responses = [self.client.post('/api/v1/auth/login/', {'username':'candidate','password':'wrong'}, format='json') for _ in range(6)]
        self.assertEqual([item.status_code for item in responses[:5]], [401] * 5)
        self.assertEqual(responses[5].status_code, 429)

    def test_refresh_logout_and_password_change(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = str(RefreshToken.for_user(self.candidate))
        response = self.client.post('/api/v1/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(response.status_code, 200)
        rotated_refresh = response.data['refresh']
        self.assertNotEqual(rotated_refresh, refresh)
        reused = self.client.post('/api/v1/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(reused.status_code, 401)
        self.assertEqual(reused.data, {'error': 'Invalid or expired refresh token.'})
        self.auth(self.candidate)
        response = self.client.post('/api/v1/auth/logout/', {'refresh': rotated_refresh}, format='json')
        self.assertEqual(response.status_code, 204)
        reused = self.client.post('/api/v1/auth/refresh/', {'refresh': rotated_refresh}, format='json')
        self.assertEqual(reused.status_code, 401)
        self.assertEqual(reused.data, {'error': 'Invalid or expired refresh token.'})
        response = self.client.post('/api/v1/auth/password/change/', {'old_password': 'StrongPass!123', 'new_password': 'OtherStrong!456'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.candidate.refresh_from_db()
        self.assertTrue(self.candidate.check_password('OtherStrong!456'))

    def test_blacklisted_refresh_token_reuse_returns_401(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = str(RefreshToken.for_user(self.candidate))
        self.auth(self.candidate)
        logout = self.client.post('/api/v1/auth/logout/', {'refresh': refresh}, format='json')
        self.assertEqual(logout.status_code, 204)
        response = self.client.post('/api/v1/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data, {'error': 'Invalid or expired refresh token.'})
        self.assertNotIn('Traceback', str(response.data))

    def test_rotated_refresh_token_reuse_returns_401(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = str(RefreshToken.for_user(self.candidate))
        rotation = self.client.post('/api/v1/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(rotation.status_code, 200)
        self.assertNotEqual(rotation.data['refresh'], refresh)
        response = self.client.post('/api/v1/auth/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data, {'error': 'Invalid or expired refresh token.'})
        self.assertNotIn('Traceback', str(response.data))

    def test_expired_refresh_token_returns_401(self):
        from rest_framework_simplejwt.tokens import RefreshToken
        refresh = RefreshToken.for_user(self.candidate)
        refresh.set_exp(lifetime=timedelta(seconds=-1))
        response = self.client.post('/api/v1/auth/refresh/', {'refresh': str(refresh)}, format='json')
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.data, {'error': 'Invalid or expired refresh token.'})
        self.assertNotIn('Traceback', str(response.data))

    def test_password_reset_response_does_not_enumerate_accounts(self):
        from django.core import mail
        response = self.client.post('/api/v1/auth/password/reset/', {'email': 'unknown@example.test'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('If an eligible account exists', response.data['detail'])
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_email_contains_api_confirmation_link(self):
        from django.core import mail
        response = self.client.post('/api/v1/auth/password/reset/', {'email': self.candidate.email}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/api/v1/auth/password/reset/confirm/?uid=', mail.outbox[0].body)

    def test_password_reset_email_link_opens_existing_web_reset_form(self):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.http import urlsafe_base64_encode
        from django.utils.encoding import force_bytes
        uid = urlsafe_base64_encode(force_bytes(self.candidate.pk))
        token = default_token_generator.make_token(self.candidate)
        response = self.client.get(f'/api/v1/auth/password/reset/confirm/?uid={uid}&token={token}')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/password-reset/', response['Location'])

    def test_email_otp_verification_consumes_code(self):
        from accounts.models import EmailOTP
        from django.contrib.auth.hashers import make_password
        user = CustomUser.objects.create_user(username='pending', email='pending@example.test', password='StrongPass!123', is_active=False, is_email_verified=False)
        otp = EmailOTP.objects.create(user=user, code='', code_hash=make_password('123456'), expires_at=timezone.now()+timedelta(minutes=10))
        response = self.client.post('/api/v1/auth/verify-email/', {'email': user.email, 'code': '123456'}, format='json')
        self.assertEqual(response.status_code, 200)
        otp.refresh_from_db(); user.refresh_from_db()
        self.assertTrue(otp.is_used)
        self.assertTrue(user.is_active and user.is_email_verified)

    @patch('api.views.send_registration_otp')
    def test_resend_otp_only_issues_for_pending_registration_and_is_generic(self, send_otp):
        pending = CustomUser.objects.create_user(username='pending', email='pending@example.test', password='StrongPass!123', is_active=False, is_email_verified=False)
        response = self.client.post('/api/v1/auth/otp/resend/', {'email': pending.email}, format='json')
        self.assertEqual(response.status_code, 200)
        send_otp.assert_called_once_with(pending)
        self.assertNotIn('email', response.data)


class CandidateAPITests(APITestBase):
    def test_profile_is_role_scoped_and_does_not_expose_resume_storage_path(self):
        self.auth(self.candidate)
        response = self.client.get('/api/v1/profile/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('resume', response.data)
        self.assertNotIn('private_media', str(response.data))
        self.auth(self.hr)
        self.assertEqual(self.client.get('/api/v1/profile/').status_code, 403)

    def test_job_discovery_filters_and_hides_unapproved_jobs(self):
        hidden = Job.objects.create(company=self.company, recruiter=self.hr, title='Hidden', description='x', job_type='full_time', work_mode='onsite', location='Delhi', application_deadline=timezone.localdate()+timedelta(days=5), contact_email='jobs@example.test', status='pending_approval', is_approved=False)
        response = self.client.get('/api/v1/jobs/?location=Pune&job_type=full_time&ordering=title')
        self.assertEqual(response.status_code, 200)
        results = response.data['results']
        self.assertEqual([x['id'] for x in results], [self.job.id])
        self.assertNotIn(hidden.id, [x['id'] for x in results])

    def test_apply_duplicate_saved_job_and_application_idor(self):
        self.auth(self.candidate)
        upload = SimpleUploadedFile('resume.pdf', b'%PDF-1.4 test document', content_type='application/pdf')
        response = self.client.post('/api/v1/applications/submit/', {'job': self.job.id, 'resume': upload}, format='multipart')
        self.assertEqual(response.status_code, 201, response.data)
        app = JobApplication.objects.get(candidate=self.candidate, job=self.job)
        self.assertEqual(app.resume.storage.__class__.__name__, 'PrivateResumeStorage')
        self.assertEqual(self.client.post('/api/v1/applications/submit/', {'job': self.job.id}, format='json').status_code, 400)
        other = CustomUser.objects.create_user(username='other', email='o@example.test', password='StrongPass!123', role='employee', is_email_verified=True)
        self.auth(other)
        self.assertEqual(self.client.get(f'/api/v1/applications/{app.pk}/').status_code, 404)
        self.auth(self.candidate)
        self.assertEqual(self.client.post('/api/v1/saved-jobs/', {'job': self.job.id}, format='json').status_code, 201)
        self.assertEqual(self.client.get('/api/v1/saved-jobs/').status_code, 200)

    def test_candidate_can_only_download_own_private_resume(self):
        self.auth(self.candidate)
        upload = SimpleUploadedFile('private.pdf', b'%PDF-1.4 candidate', content_type='application/pdf')
        response = self.client.put('/api/v1/profile/resume/', {'resume': upload}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn('url', response.data['resume'])
        response = self.client.get('/api/v1/profile/resume/download/')
        self.assertEqual(response.status_code, 200)
        response.close()
        self.auth(self.hr)
        self.assertEqual(self.client.get('/api/v1/profile/resume/download/').status_code, 403)

    def test_invalid_resume_upload_is_rejected(self):
        self.auth(self.candidate)
        upload = SimpleUploadedFile('bad.exe', b'MZ executable', content_type='application/octet-stream')
        response = self.client.put('/api/v1/profile/resume/', {'resume': upload}, format='multipart')
        self.assertEqual(response.status_code, 400)

    def test_candidate_owned_education_crud(self):
        self.auth(self.candidate)
        response = self.client.post('/api/v1/profile/education/', {'degree':'BSc','institution':'University','start_year':2020,'end_year':2024}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.client.get('/api/v1/profile/education/').status_code, 200)


class HRAndAdminAPITests(APITestBase):
    def application(self, candidate=None):
        candidate = candidate or self.candidate
        from django.core.files.base import ContentFile
        app = JobApplication(candidate=candidate, job=self.job, cover_letter='Hello')
        app.resume.save('candidate.pdf', ContentFile(b'%PDF-1.4 sample'), save=True)
        return app

    def test_unapproved_hr_cannot_manage_resources_and_approved_hr_is_scoped(self):
        self.auth(self.hr)
        self.assertEqual(self.client.get('/api/v1/hr/jobs/').status_code, 200)
        second = CustomUser.objects.create_user(username='hr2', email='hr2@example.test', password='StrongPass!123', role='hr', is_email_verified=True, is_recruiter_verified=True)
        second_profile = RecruiterProfile.objects.create(user=second, full_name='Second HR', is_approved=True)
        second_company = Company.objects.create(recruiter=second_profile, name='Other Co', description='Other', city='Delhi', country='India', is_approved=True)
        other_job = Job.objects.create(company=second_company, recruiter=second, title='Other', description='x', job_type='full_time', work_mode='remote', location='Delhi', application_deadline=timezone.localdate()+timedelta(days=5), contact_email='x@example.test')
        self.assertNotIn(other_job.id, [item['id'] for item in self.client.get('/api/v1/hr/jobs/').data['results']])
        unapproved = CustomUser.objects.create_user(username='pendinghr', email='p@example.test', password='StrongPass!123', role='hr', is_email_verified=True)
        RecruiterProfile.objects.create(user=unapproved, full_name='Pending')
        self.auth(unapproved)
        self.assertEqual(self.client.get('/api/v1/hr/jobs/').status_code, 403)
        self.assertEqual(self.client.get('/api/v1/hr/applicants/').status_code, 403)
        self.assertEqual(self.client.get('/api/v1/hr/dashboard/').status_code, 403)

        rejected = CustomUser.objects.create_user(
            username='rejectedhr',
            email='rejected@example.test',
            password='StrongPass!123',
            role='hr',
            is_email_verified=True,
            is_recruiter_verified=True,
        )
        RecruiterProfile.objects.create(user=rejected, full_name='Rejected', is_approved=False)
        self.auth(rejected)
        self.assertEqual(self.client.get('/api/v1/hr/jobs/').status_code, 403)
        self.assertEqual(self.client.get('/api/v1/hr/applicants/').status_code, 403)

        self.auth(self.candidate)
        self.assertEqual(self.client.get('/api/v1/hr/applicants/').status_code, 403)
        self.auth(self.admin)
        self.assertEqual(self.client.get('/api/v1/hr/applicants/').status_code, 403)
        self.assertEqual(self.client.get('/api/v1/admin/dashboard/').status_code, 200)

    def test_hr_applicant_and_resume_access_are_owned_by_job_recruiter(self):
        app = self.application()
        self.auth(self.hr)
        self.assertEqual(self.client.get('/api/v1/hr/applicants/').status_code, 200)
        response = self.client.get(f'/api/v1/hr/applicants/{app.pk}/resume/')
        self.assertEqual(response.status_code, 200)
        response.close()
        other = CustomUser.objects.create_user(username='hr2', email='hr2@example.test', password='StrongPass!123', role='hr', is_email_verified=True, is_recruiter_verified=True)
        other_profile = RecruiterProfile.objects.create(user=other, full_name='Other HR', is_approved=True)
        Company.objects.create(recruiter=other_profile, name='Other Co', description='Other', city='Delhi', country='India', is_approved=True)
        self.auth(other)
        self.assertEqual(self.client.get(f'/api/v1/hr/applicants/{app.pk}/resume/').status_code, 404)

    def test_hr_can_submit_company_for_admin_approval_after_hr_approval(self):
        self.company.delete()
        self.auth(self.hr)
        response = self.client.post('/api/v1/hr/company/', {'name':'New Co','description':'A company','city':'Pune','country':'India'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data['is_approved'] if 'is_approved' in response.data else False)
        company = Company.objects.get(recruiter=self.hr_profile)
        self.assertFalse(company.is_approved)

    def test_hr_interview_create_and_actions_are_job_scoped(self):
        app = self.application()
        self.auth(self.hr)
        response = self.client.post('/api/v1/hr/interviews/', {'application_id':app.pk,'interview_date':str(timezone.localdate()+timedelta(days=2)),'interview_time':'10:00:00','interview_mode':'online','meeting_link':'https://meet.example.test/room'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        interview = Interview.objects.get(application=app)
        self.assertEqual(interview.candidate, self.candidate)
        self.assertEqual(self.client.post(f'/api/v1/hr/interviews/{interview.pk}/complete/').status_code, 200)
        self.assertTrue(Notification.objects.filter(user=self.candidate, notification_type='interview').exists())

    def test_hr_status_update_notifies_candidate_and_dashboard_is_scoped(self):
        app = self.application()
        self.auth(self.hr)
        response = self.client.patch(f'/api/v1/hr/applicants/{app.pk}/status/', {'status':'shortlisted'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertTrue(Notification.objects.filter(user=self.candidate, notification_type='status').exists())
        self.assertEqual(self.client.get('/api/v1/hr/dashboard/').data['total_applications'], 1)

    def test_admin_approval_chain_and_role_restriction(self):
        self.auth(self.candidate)
        self.assertEqual(self.client.get('/api/v1/admin/dashboard/').status_code, 403)
        self.auth(self.admin)
        pending_hr = CustomUser.objects.create_user(username='newhr', email='newhr@example.test', password='StrongPass!123', role='hr', is_email_verified=True)
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='New HR')
        response = self.client.post(f'/api/v1/admin/hrs/{pending_profile.pk}/approve/')
        self.assertEqual(response.status_code, 200, response.data)
        pending_profile.refresh_from_db()
        self.assertTrue(pending_profile.is_approved)
        self.assertEqual(self.client.get('/api/v1/admin/dashboard/').status_code, 200)

    def test_admin_job_approval_requires_company_approval(self):
        self.auth(self.admin)
        self.company.is_approved = self.company.is_verified = False
        self.company.save()
        job = Job.objects.create(company=self.company, recruiter=self.hr, title='Pending job', description='x', job_type='full_time', work_mode='onsite', location='Pune', application_deadline=timezone.localdate()+timedelta(days=5), contact_email='jobs@example.test', status='pending_approval')
        response = self.client.post(f'/api/v1/admin/jobs/{job.pk}/approve/')
        self.assertEqual(response.status_code, 400)

    def test_openapi_schema_route_resolves(self):
        response = self.client.get('/api/v1/schema/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('openapi', response.data)
