import smtplib
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command, CommandError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.cache import cache
from django.db import IntegrityError, OperationalError
from django.test import TestCase
from django.test import override_settings

from JobConnect import settings as jobconnect_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser, EmailOTP, JobSeekerProfile, RecruiterProfile, Skill
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job, JobCategory, SavedJob
from notifications.models import Conversation, Message, Notification


class HireConnectTests(TestCase):
    password = 'Password123!'

    def setUp(self):
        cache.clear()
        self.skill = Skill.objects.create(name='Django')
        self.category = JobCategory.objects.create(name='Technology')
        self.employee = CustomUser.objects.create_user(
            username='employee',
            email='employee@example.com',
            password=self.password,
            role=CustomUser.Roles.EMPLOYEE,
        )
        self.employee_profile = JobSeekerProfile.objects.create(user=self.employee, full_name='Employee One')
        self.employee_profile.skills.add(self.skill)
        self.hr = CustomUser.objects.create_user(
            username='hr',
            email='hr@example.com',
            password=self.password,
            role=CustomUser.Roles.HR,
            is_recruiter_verified=True,
            is_verified=True,
        )
        self.hr_profile = RecruiterProfile.objects.create(user=self.hr, full_name='HR One', is_verified=True, is_approved=True)
        self.company = Company.objects.create(recruiter=self.hr_profile, name='Acme', description='Great company', city='Remote', country='USA', is_approved=True, is_verified=True)
        self.job = Job.objects.create(
            company=self.company,
            recruiter=self.hr,
            category=self.category,
            title='Django Developer',
            description='Build apps',
            min_experience=1,
            max_experience=5,
            min_salary=50000,
            max_salary=90000,
            job_type=Job.JobType.FULL_TIME,
            work_mode=Job.WorkMode.REMOTE,
            location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=10),
            contact_email='jobs@example.com',
            status=Job.Status.ACTIVE,
            is_approved=True,
        )
        self.job.required_skills.add(self.skill)
        self.admin_user = CustomUser.objects.create_user(
            username='adminuser',
            email='admin@example.com',
            password=self.password,
            role=CustomUser.Roles.ADMIN,
            is_staff=True,
            is_superuser=True,
        )

    def login_post(self, identifier, password=None, role=CustomUser.Roles.EMPLOYEE, remember=False):
        return self.client.post(reverse('accounts:login'), {
            'login_identifier': identifier,
            'password': password or self.password,
            'selected_role': role,
            'remember_me': 'on' if remember else '',
        })

    def test_user_registration_prevents_duplicate_email(self):
        response = self.client.post(reverse('accounts:register_jobseeker'), {
            'username': 'new',
            'email': 'employee@example.com',
            'phone_number': '',
            'password1': self.password,
            'password2': self.password,
        })
        self.assertContains(response, 'already exists')

    def test_user_registration_prevents_case_insensitive_duplicate_email(self):
        response = self.client.post(reverse('accounts:register_recruiter'), {
            'username': 'newhrcase',
            'email': 'HR@EXAMPLE.COM',
            'phone_number': '9999999998',
            'password1': self.password,
            'password2': self.password,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')

    def test_registration_rolls_back_user_if_profile_creation_fails(self):
        self.client.raise_request_exception = False
        with patch('accounts.forms.JobSeekerProfile.objects.create', side_effect=OperationalError('profile write failed')):
            with self.assertLogs('accounts.views', level='ERROR') as captured:
                response = self.client.post(reverse('accounts:register_jobseeker'), {
                    'username': 'rollbackuser',
                    'email': 'rollbackuser@example.com',
                    'phone_number': '9999999997',
                    'password1': self.password,
                    'password2': self.password,
                })
        self.assertEqual(response.status_code, 500)
        self.assertFalse(CustomUser.objects.filter(username='rollbackuser').exists())
        self.assertIn('OperationalError', '\n'.join(captured.output))
        self.assertNotIn('rollbackuser@example.com', '\n'.join(captured.output))

    def test_registration_handles_concurrent_integrity_error_cleanly(self):
        with patch('accounts.forms.JobSeekerRegistrationForm.save', side_effect=IntegrityError('duplicate')):
            response = self.client.post(reverse('accounts:register_jobseeker'), {
                'username': 'raceuser',
                'email': 'raceuser@example.com',
                'phone_number': '9999999994',
                'password1': self.password,
                'password2': self.password,
            })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already exists')

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
    def test_newly_registered_employee_and_hr_can_login_with_debug_false(self):
        emp_reg = self.client.post(reverse('accounts:register_employee'), {
            'username': 'freshemployee',
            'email': 'freshemployee@example.com',
            'phone_number': '9999999901',
            'password1': self.password,
            'password2': self.password,
        })
        emp_user = CustomUser.objects.get(email='freshemployee@example.com')
        self.assertRedirects(emp_reg, reverse('accounts:verify_registration_otp', args=[emp_user.pk]))
        emp_otp = EmailOTP.objects.get(user=emp_user, is_used=False)
        self.client.post(reverse('accounts:verify_registration_otp', args=[emp_user.pk]), {'code': emp_otp.code})
        self.client.logout()
        emp_login = self.client.post(
            reverse('accounts:login'),
            {
                'login_identifier': 'freshemployee@example.com',
                'password': self.password,
                'selected_role': CustomUser.Roles.EMPLOYEE,
            },
            follow=True,
        )
        self.assertRedirects(emp_login, reverse('employee:dashboard'))
        self.assertEqual(emp_login.status_code, 200)
        self.client.logout()

        hr_reg = self.client.post(reverse('accounts:register_recruiter'), {
            'username': 'freshhr',
            'email': 'freshhr@example.com',
            'phone_number': '9999999902',
            'password1': self.password,
            'password2': self.password,
        })
        hr_user = CustomUser.objects.get(email='freshhr@example.com')
        self.assertRedirects(hr_reg, reverse('accounts:verify_registration_otp', args=[hr_user.pk]))
        hr_otp = EmailOTP.objects.get(user=hr_user, is_used=False)
        self.client.post(reverse('accounts:verify_registration_otp', args=[hr_user.pk]), {'code': hr_otp.code})
        self.client.logout()
        hr_login = self.client.post(
            reverse('accounts:login'),
            {
                'login_identifier': 'freshhr@example.com',
                'password': self.password,
                'selected_role': CustomUser.Roles.HR,
            },
            follow=True,
        )
        self.assertRedirects(hr_login, reverse('hr:approval_pending'))
        self.assertEqual(hr_login.status_code, 200)

    def test_admin_login_using_admin_tab(self):
        response = self.login_post('admin@example.com', role=CustomUser.Roles.ADMIN)
        self.assertRedirects(response, reverse('portal_admin:dashboard'))

    def test_admin_login_blocked_through_hr_tab(self):
        response = self.login_post('admin@example.com', role=CustomUser.Roles.HR)
        self.assertContains(response, 'This account is not authorized for the selected login type.')

    def test_admin_login_blocked_through_employee_tab(self):
        response = self.login_post('admin@example.com', role=CustomUser.Roles.EMPLOYEE)
        self.assertContains(response, 'This account is not authorized for the selected login type.')

    def test_hr_login_using_hr_tab(self):
        response = self.login_post('hr', role=CustomUser.Roles.HR)
        self.assertRedirects(response, reverse('hr:dashboard'))

    def test_hr_login_blocked_through_admin_tab(self):
        response = self.login_post('hr@example.com', role=CustomUser.Roles.ADMIN)
        self.assertContains(response, 'This account is not authorized for the selected login type.')

    def test_employee_login_using_employee_tab(self):
        response = self.login_post('employee@example.com', role=CustomUser.Roles.EMPLOYEE)
        self.assertRedirects(response, reverse('employee:dashboard'))

    def test_employee_login_blocked_through_hr_tab(self):
        response = self.login_post('employee@example.com', role=CustomUser.Roles.HR)
        self.assertContains(response, 'This account is not authorized for the selected login type.')

    def test_invalid_password(self):
        response = self.login_post('employee@example.com', password='wrong-password', role=CustomUser.Roles.EMPLOYEE)
        self.assertContains(response, 'Invalid username/email or password.')

    def test_backend_database_failure_logs_context_without_credentials(self):
        private_email = 'private-backend@example.test'
        private_password = 'private-backend-password'
        self.client.raise_request_exception = False
        with patch(
            'accounts.models.CustomUser.objects.get',
            side_effect=OperationalError('{} {}'.format(private_email, private_password)),
        ):
            with self.assertLogs('accounts.backends', level='ERROR') as backend_logs:
                response = self.client.post(reverse('accounts:login'), {
                    'login_identifier': private_email,
                    'password': private_password,
                    'selected_role': CustomUser.Roles.ADMIN,
                })

        self.assertEqual(response.status_code, 500)
        combined = '\n'.join(backend_logs.output)
        self.assertIn('OperationalError', combined)
        self.assertNotIn(private_email, combined)
        self.assertNotIn(private_password, combined)

    def test_inactive_account(self):
        self.employee.is_active = False
        self.employee.save(update_fields=['is_active'])
        response = self.login_post('employee@example.com', role=CustomUser.Roles.EMPLOYEE)
        self.assertContains(response, 'Your account is inactive. Please contact the administrator.')

    def test_hr_approval_pending_redirect(self):
        pending = CustomUser.objects.create_user(username='pendinghr', email='pendinghr@example.com', password=self.password, role=CustomUser.Roles.HR)
        RecruiterProfile.objects.create(user=pending, full_name='Pending HR')
        response = self.login_post('pendinghr@example.com', role=CustomUser.Roles.HR)
        self.assertRedirects(response, reverse('hr:approval_pending'))

    def test_approved_hr_dashboard_redirect(self):
        response = self.login_post('hr@example.com', role=CustomUser.Roles.HR)
        self.assertRedirects(response, reverse('hr:dashboard'))

    def test_employee_dashboard_redirect(self):
        response = self.login_post('employee', role=CustomUser.Roles.EMPLOYEE)
        self.assertRedirects(response, reverse('employee:dashboard'))

    def test_admin_dashboard_redirect(self):
        response = self.login_post('adminuser', role=CustomUser.Roles.ADMIN)
        self.assertRedirects(response, reverse('portal_admin:dashboard'))

    def test_employee_blocked_from_hr_dashboard(self):
        self.client.login(username='employee', password=self.password)
        response = self.client.get(reverse('hr:dashboard'))
        self.assertRedirects(response, reverse('employee:dashboard'))

    def test_hr_blocked_from_admin_dashboard(self):
        self.client.login(username='hr', password=self.password)
        response = self.client.get(reverse('portal_admin:dashboard'))
        self.assertRedirects(response, reverse('hr:dashboard'))

    def test_admin_access_to_admin_dashboard(self):
        self.client.login(username='adminuser', password=self.password)
        response = self.client.get(reverse('portal_admin:dashboard'))
        self.assertEqual(response.status_code, 200)

    @override_settings(DEBUG=False, SECURE_SSL_REDIRECT=False)
    def test_admin_login_and_dashboard_with_debug_false(self):
        response = self.client.post(
            reverse('accounts:login'),
            {
                'login_identifier': 'admin@example.com',
                'password': self.password,
                'selected_role': CustomUser.Roles.ADMIN,
            },
            follow=True,
        )
        self.assertRedirects(response, reverse('portal_admin:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_admin_dashboard_handles_null_monthly_user_created_at(self):
        self.client.login(username='adminuser', password=self.password)
        mock_qs = MagicMock()
        mock_qs.values.return_value.annotate.return_value.order_by.return_value = [
            {'month': None, 'total': 1},
        ]
        with patch.object(CustomUser.objects, 'annotate', return_value=mock_qs):
            response = self.client.get(reverse('portal_admin:dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_logging_configuration_emits_errors_when_debug_false(self):
        self.assertIn('console', jobconnect_settings.LOGGING['handlers'])
        self.assertNotIn('filters', jobconnect_settings.LOGGING['handlers']['console'])
        self.assertNotIn('django.request', jobconnect_settings.LOGGING['loggers'])
        self.assertEqual(jobconnect_settings.LOGGING['loggers']['accounts']['handlers'], ['console'])

    def test_admin_hr_user_listing_does_not_create_profiles_on_get(self):
        profileless_hr = CustomUser.objects.create_user(
            username='profilelesshr', email='profilelesshr@example.com', password=self.password,
            role=CustomUser.Roles.HR,
        )
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('portal_admin:hr_users'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'profilelesshr@example.com')
        self.assertContains(response, 'Not generated')
        self.assertFalse(RecruiterProfile.objects.filter(user=profileless_hr).exists())

    def test_empty_dashboard_charts_show_helpful_states(self):
        self.client.force_login(self.hr)
        response = self.client.get(reverse('hr:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No application activity yet')
        self.assertContains(response, 'No applications yet')
        self.assertNotContains(response, '<canvas id="usersChart"')
        self.assertNotContains(response, '<canvas id="statusChart"')

        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('portal_admin:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No applications yet')
        self.assertNotContains(response, '<canvas id="statusChart"')

    def test_admin_panel_routes_are_distinct_and_report_real_data(self):
        JobApplication.objects.create(
            candidate=self.employee, job=self.job, resume='admin-report.pdf',
            status=JobApplication.Status.SELECTED,
        )
        interview = Interview.objects.create(
            application=JobApplication.objects.get(candidate=self.employee, job=self.job),
            recruiter=self.hr, candidate=self.employee,
            interview_date=timezone.localdate() + timedelta(days=2), interview_time='11:00',
            interview_mode=Interview.Mode.ONLINE,
        )
        pending_hr = CustomUser.objects.create_user(
            username='adminpendinghr', email='adminpendinghr@example.test', password=self.password,
            role=CustomUser.Roles.HR, is_email_verified=True, is_active=True,
        )
        RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Recruiter')

        self.client.force_login(self.admin_user)
        response = self.client.get(reverse('portal_admin:employees'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(user.role == CustomUser.Roles.EMPLOYEE for user in response.context['users']))

        response = self.client.get(reverse('portal_admin:hr_users'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(user.role == CustomUser.Roles.HR for user in response.context['users']))

        response = self.client.get(reverse('portal_admin:hr_approvals'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual([user.pk for user in response.context['users']], [pending_hr.pk])

        response = self.client.get(reverse('portal_admin:companies'))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse('portal_admin:jobs'))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse('portal_admin:applications'))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse('portal_admin:interviews'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['interviews']), [interview])

        response = self.client.get(reverse('portal_admin:reports'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_applications'], 1)
        status_data = {item['label']: item['total'] for item in response.context['application_status_chart']}
        self.assertEqual(status_data['Selected'], 1)

        self.client.force_login(self.employee)
        response = self.client.get(reverse('portal_admin:reports'))
        self.assertRedirects(response, reverse('employee:dashboard'))

    def test_admin_can_verify_company_and_non_admin_cannot(self):
        pending_hr = CustomUser.objects.create_user(
            username='pendingcompanyhr', email='pendingcompanyhr@example.test',
            password=self.password, role=CustomUser.Roles.HR, is_active=True,
            is_email_verified=True, is_recruiter_verified=True,
        )
        pending_profile = RecruiterProfile.objects.create(
            user=pending_hr, full_name='Pending Company HR', is_verified=True, is_approved=True,
        )
        unverified = Company.objects.create(
            recruiter=pending_profile, name='Pending Acme', description='Fictional pending company',
            city='Test City', country='Test Country', is_approved=False, is_verified=False,
        )
        self.client.login(username='hr', password=self.password)
        response = self.client.post(reverse('dashboard:verify_company', args=[unverified.pk]))
        self.assertRedirects(response, reverse('hr:dashboard'))
        unverified.refresh_from_db()
        self.assertFalse(unverified.is_approved)

        self.client.logout()
        self.client.login(username='adminuser', password=self.password)
        response = self.client.post(reverse('dashboard:verify_company', args=[unverified.pk]))
        self.assertEqual(response.status_code, 302)
        unverified.refresh_from_db()
        self.assertTrue(unverified.is_approved)
        self.assertTrue(unverified.is_verified)

    def test_admin_cannot_verify_company_before_recruiter_approval(self):
        pending_hr = CustomUser.objects.create_user(
            username='companypendinghr', email='companypendinghr@example.test', password=self.password,
            role=CustomUser.Roles.HR, is_active=True, is_email_verified=True,
        )
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Recruiter')
        company = Company.objects.create(
            recruiter=pending_profile, name='Pending Recruiter Company', description='Pending recruiter company',
            city='Test City', country='Test Country', is_approved=False, is_verified=False,
        )
        self.client.force_login(self.admin_user)
        response = self.client.post(reverse('dashboard:verify_company', args=[company.pk]), follow=True)
        self.assertRedirects(response, reverse('portal_admin:companies'))
        self.assertContains(response, 'Approve the recruiter before verifying the company.')
        company.refresh_from_db()
        self.assertFalse(company.is_approved)
        self.assertFalse(company.is_verified)

    def test_logout(self):
        self.client.login(username='employee', password=self.password)
        response = self.client.post(reverse('accounts:logout'))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_remember_me_session_behavior(self):
        response = self.login_post('employee@example.com', role=CustomUser.Roles.EMPLOYEE, remember=False)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session.get_expire_at_browser_close(), True)
        self.client.logout()
        response = self.login_post('employee@example.com', role=CustomUser.Roles.EMPLOYEE, remember=True)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session.get_expire_at_browser_close(), False)

    def test_login_is_rate_limited_by_ip_and_identifier(self):
        for _ in range(5):
            response = self.login_post('employee@example.com', password='wrong-password')
            self.assertEqual(response.status_code, 200)
        response = self.login_post('employee@example.com', password='wrong-password')
        self.assertEqual(response.status_code, 429)

    def test_password_reset_is_rate_limited(self):
        url = reverse('accounts:password_reset')
        for _ in range(5):
            self.assertEqual(self.client.post(url, {'email': 'nobody@example.test'}).status_code, 302)
        self.assertEqual(self.client.post(url, {'email': 'nobody@example.test'}).status_code, 429)

    def test_password_reset_does_not_share_ip_quota_across_render_clients(self):
        url = reverse('accounts:password_reset')
        with override_settings(IS_RENDER=True):
            for index in range(11):
                response = self.client.post(
                    url,
                    {'email': 'unknown-{}@example.test'.format(index)},
                    REMOTE_ADDR='10.0.0.5',
                    HTTP_X_FORWARDED_FOR='198.51.100.250, 203.0.113.{}'.format(index + 1),
                )
                self.assertEqual(response.status_code, 302)

    def test_password_reset_uses_rightmost_forwarded_client_ip(self):
        url = reverse('accounts:password_reset')
        with override_settings(IS_RENDER=True):
            for index in range(10):
                response = self.client.post(
                    url,
                    {'email': 'unknown-{}@example.test'.format(index)},
                    REMOTE_ADDR='10.0.0.5',
                    HTTP_X_FORWARDED_FOR='192.0.2.{}, 203.0.113.25'.format(index + 1),
                )
                self.assertEqual(response.status_code, 302)

            response = self.client.post(
                url,
                {'email': 'unknown-11@example.test'},
                REMOTE_ADDR='10.0.0.5',
                HTTP_X_FORWARDED_FOR='198.51.100.1, 203.0.113.25',
            )
            self.assertEqual(response.status_code, 429)

    def test_password_reset_wait_window_expiry_allows_generic_request(self):
        from django.core import mail

        user = CustomUser.objects.create_user(
            username='reset_hr',
            email='reset-hr@example.test',
            password=self.password,
            role=CustomUser.Roles.HR,
            is_email_verified=True,
        )
        url = reverse('accounts:password_reset')
        email = user.email
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            with patch('django.contrib.auth.forms.PasswordResetForm.save') as save:
                for _ in range(5):
                    response = self.client.post(url, {'email': email})
                    self.assertEqual(response.status_code, 302)
                self.assertEqual(save.call_count, 5)

                blocked = self.client.post(url, {'email': email})
                self.assertEqual(blocked.status_code, 429)
                self.assertEqual(save.call_count, 5)

            identity_key = 'password-reset:identity:{}'.format(email)
            cache_key = 'rate-limit:password-reset:{}'.format(
                sha256(identity_key.casefold().encode('utf-8')).hexdigest()
            )
            self.assertTrue(cache.touch(cache_key, timeout=0))

            response = self.client.post(url, {'email': email})
            self.assertRedirects(response, reverse('accounts:login'))
            self.assertEqual(len(mail.outbox), 1)

            unknown_response = self.client.post(
                url,
                {'email': 'not-a-user@example.test'},
                REMOTE_ADDR='192.0.2.45',
            )
            self.assertEqual(unknown_response.status_code, response.status_code)
            self.assertEqual(unknown_response['Location'], response['Location'])
            self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_email_failure_is_logged_safely_and_stays_generic(self):
        from django.contrib.auth.forms import PasswordResetForm

        private_email = self.hr.email
        private_marker = 'smtp-private-marker'
        failure = smtplib.SMTPAuthenticationError(
            535,
            'Rejected {} {}'.format(private_email, private_marker).encode(),
        )
        with patch.object(PasswordResetForm, 'save', side_effect=failure):
            with self.assertLogs('accounts.views', level='ERROR') as captured:
                response = self.client.post(
                    reverse('accounts:password_reset'),
                    {'email': private_email},
                )

        self.assertRedirects(response, reverse('accounts:login'))
        self.assertIn('SMTPAuthenticationError', '\n'.join(captured.output))
        self.assertNotIn(private_email, '\n'.join(captured.output))
        self.assertNotIn(private_marker, '\n'.join(captured.output))

    def test_password_reset_confirmation_is_rate_limited(self):
        url = reverse('accounts:password_reset_confirm', args=['invalid', 'invalid'])
        for _ in range(10):
            self.assertEqual(self.client.post(url, {}).status_code, 200)
        self.assertEqual(self.client.post(url, {}).status_code, 429)

    def test_email_backend_uses_smtp_when_gmail_credentials_exist(self):
        backend = jobconnect_settings.resolve_email_backend(
            email_backend=None,
            email_host_user='test@example.com',
            email_host_password='app-password',
        )
        self.assertEqual(backend, 'django.core.mail.backends.smtp.EmailBackend')

    def test_email_backend_falls_back_to_console_when_unconfigured(self):
        backend = jobconnect_settings.resolve_email_backend(
            email_backend=None,
            email_host_user='',
            email_host_password='',
        )
        self.assertEqual(backend, 'django.core.mail.backends.console.EmailBackend')

    def test_production_secret_requires_strong_value(self):
        with self.assertRaises(ImproperlyConfigured):
            jobconnect_settings.resolve_secret_key('weak', 'production')
        strong_secret = 'a-strong-production-secret-with-more-than-fifty-characters'
        self.assertEqual(jobconnect_settings.resolve_secret_key(strong_secret, 'production'), strong_secret)

    def test_bool_config_reads_false_values(self):
        with patch('JobConnect.settings.config', return_value='False'):
            self.assertFalse(jobconnect_settings.bool_config('DEBUG', default=True))

    @patch('accounts.views.send_mail', side_effect=OSError('SMTP unavailable'))
    def test_employee_registration_reports_email_delivery_failure(self, send_mail):
        response = self.client.post(reverse('accounts:register_employee'), {
            'username': 'emailfailure',
            'email': 'emailfailure@example.com',
            'phone_number': '',
            'password1': self.password,
            'password2': self.password,
        }, follow=True)
        user = CustomUser.objects.get(email='emailfailure@example.com')
        self.assertContains(response, 'verification email could not be sent')
        self.assertFalse(user.is_active)
        self.assertTrue(EmailOTP.objects.filter(user=user, is_used=False).exists())
        send_mail.assert_called_once()

    @patch('accounts.views.send_mail')
    def test_unverified_user_can_resend_registration_otp(self, send_mail):
        user = CustomUser.objects.create_user(
            username='resend', email='resend@example.com', password=self.password,
            role=CustomUser.Roles.EMPLOYEE, is_active=False, is_email_verified=False,
        )
        previous = EmailOTP.objects.create(
            user=user, code='123456', purpose=EmailOTP.Purpose.REGISTRATION,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        response = self.client.post(reverse('accounts:resend_registration_otp', args=[user.pk]))
        self.assertRedirects(response, reverse('accounts:verify_registration_otp', args=[user.pk]))
        previous.refresh_from_db()
        self.assertTrue(previous.is_used)
        self.assertTrue(EmailOTP.objects.filter(user=user, is_used=False).exists())
        send_mail.assert_called_once()

    @patch('accounts.views.send_mail')
    def test_resend_otp_rejects_get_without_sending(self, send_mail):
        user = CustomUser.objects.create_user(
            username='resendget', email='resendget@example.com', password=self.password,
            role=CustomUser.Roles.EMPLOYEE, is_active=False, is_email_verified=False,
        )
        response = self.client.get(reverse('accounts:resend_registration_otp', args=[user.pk]))
        self.assertRedirects(response, reverse('accounts:verify_registration_otp', args=[user.pk]))
        send_mail.assert_not_called()

    @patch('accounts.views.send_mail')
    def test_resend_otp_is_rate_limited(self, send_mail):
        user = CustomUser.objects.create_user(
            username='ratelimited', email='ratelimited@example.com', password=self.password,
            role=CustomUser.Roles.EMPLOYEE, is_active=False, is_email_verified=False,
        )
        for code in ['100001', '100002', '100003', '100004', '100005']:
            EmailOTP.objects.create(
                user=user, code=code, purpose=EmailOTP.Purpose.REGISTRATION,
                expires_at=timezone.now() + timedelta(minutes=10),
            )
        response = self.client.post(reverse('accounts:resend_registration_otp', args=[user.pk]), follow=True)
        self.assertContains(response, 'Too many verification codes were requested')
        self.assertEqual(EmailOTP.objects.filter(user=user).count(), 5)
        send_mail.assert_not_called()

    @patch('accounts.views.send_mail')
    def test_otp_resend_endpoint_rate_limit_returns_429(self, send_mail):
        user = CustomUser.objects.create_user(
            username='otpendpointlimit', email='otpendpointlimit@example.com', password=self.password,
            role=CustomUser.Roles.EMPLOYEE, is_active=False, is_email_verified=False,
        )
        url = reverse('accounts:resend_registration_otp', args=[user.pk])
        for _ in range(5):
            self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 429)
        self.assertEqual(send_mail.call_count, 5)

    @patch('accounts.views.send_mail')
    def test_verify_email_endpoint_requires_otp(self, send_mail):
        self.client.force_login(self.employee)
        response = self.client.get(reverse('accounts:verify_email'))
        self.assertRedirects(response, reverse('dashboard:home'), fetch_redirect_response=False)
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_email_verified)
        self.assertFalse(EmailOTP.objects.filter(user=self.employee).exists())

        response = self.client.post(reverse('accounts:verify_email'))
        self.assertRedirects(response, reverse('accounts:verify_registration_otp', args=[self.employee.pk]))
        self.employee.refresh_from_db()
        self.assertFalse(self.employee.is_email_verified)
        self.assertTrue(EmailOTP.objects.filter(user=self.employee, is_used=False).exists())
        send_mail.assert_called_once()

    @patch('accounts.management.commands.seed_data.settings')
    def test_demo_seed_command_refuses_production(self, mocked_settings):
        mocked_settings.DEPLOYMENT_ENV = 'production'
        with self.assertRaises(CommandError):
            call_command('seed_data')

    @patch('accounts.management.commands.seed_data.config', return_value='')
    def test_demo_seed_requires_passwords_before_writing_records(self, _config):
        user_count = CustomUser.objects.count()
        with self.assertRaises(CommandError):
            call_command('seed_data')
        self.assertEqual(CustomUser.objects.count(), user_count)

    def test_recruiter_registration(self):
        response = self.client.post(reverse('accounts:register_recruiter'), {
            'username': 'newhr',
            'email': 'newhr@example.com',
            'phone_number': '',
            'password1': self.password,
            'password2': self.password,
        })
        user = CustomUser.objects.get(email='newhr@example.com', role=CustomUser.Roles.HR)
        self.assertRedirects(response, reverse('accounts:verify_registration_otp', args=[user.pk]))
        self.assertFalse(user.is_active)
        self.assertTrue(EmailOTP.objects.filter(user=user, is_used=False).exists())

    def test_employee_registration_otp_verification_activates_account(self):
        response = self.client.post(reverse('accounts:register_employee'), {
            'username': 'newemployee',
            'email': 'newemployee@example.com',
            'phone_number': '',
            'password1': self.password,
            'password2': self.password,
        })
        user = CustomUser.objects.get(email='newemployee@example.com')
        otp = EmailOTP.objects.get(user=user, is_used=False)
        self.assertRedirects(response, reverse('accounts:verify_registration_otp', args=[user.pk]))
        response = self.client.post(reverse('accounts:verify_registration_otp', args=[user.pk]), {'code': otp.code})
        self.assertRedirects(response, reverse('employee:dashboard'))
        user.refresh_from_db()
        otp.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_email_verified)
        self.assertTrue(otp.is_used)

    def test_registration_otp_is_consumed_after_five_failed_attempts(self):
        user = CustomUser.objects.create_user(
            username='otpbruteforce', email='otpbruteforce@example.com', password=self.password,
            role=CustomUser.Roles.EMPLOYEE, is_active=False, is_email_verified=False,
        )
        otp = EmailOTP.objects.create(
            user=user, code='654321', purpose=EmailOTP.Purpose.REGISTRATION,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        url = reverse('accounts:verify_registration_otp', args=[user.pk])
        for _ in range(5):
            response = self.client.post(url, {'code': '000000'})
            self.assertEqual(response.status_code, 200)
        otp.refresh_from_db()
        self.assertEqual(otp.failed_attempts, 5)
        self.assertTrue(otp.is_used)
        response = self.client.post(url, {'code': otp.code})
        self.assertEqual(response.status_code, 429)
        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)

    def test_hr_approval_by_admin(self):
        pending = CustomUser.objects.create_user(
            username='approvehr', email='approvehr@example.com', password=self.password,
            role=CustomUser.Roles.HR, is_active=True, is_email_verified=True,
        )
        RecruiterProfile.objects.create(user=pending, full_name='Approve HR')
        self.client.login(username='adminuser', password=self.password)
        response = self.client.post(reverse('dashboard:verify_recruiter', args=[pending.pk]))
        self.assertEqual(response.status_code, 302)
        pending.refresh_from_db()
        pending.recruiter_profile.refresh_from_db()
        self.assertTrue(pending.is_recruiter_verified)
        self.assertTrue(pending.recruiter_profile.is_approved)

    def test_admin_cannot_approve_hr_before_email_verification(self):
        pending = CustomUser.objects.create_user(
            username='unverifiedapprovehr', email='unverifiedapprovehr@example.com', password=self.password,
            role=CustomUser.Roles.HR, is_active=False, is_email_verified=False,
        )
        RecruiterProfile.objects.create(user=pending, full_name='Unverified HR')
        self.client.force_login(self.admin_user)
        response = self.client.post(reverse('dashboard:verify_recruiter', args=[pending.pk]), follow=True)
        self.assertRedirects(response, reverse('portal_admin:hr_approvals'))
        self.assertContains(response, 'must activate the account and verify email')
        pending.refresh_from_db()
        self.assertFalse(pending.is_recruiter_verified)

    def test_job_creation_requires_approved_hr(self):
        self.client.login(username='hr', password=self.password)
        response = self.client.get(reverse('jobs:create'))
        self.assertNotContains(response, 'Is approved:')
        self.assertNotContains(response, 'Is featured:')
        response = self.client.post(reverse('jobs:create'), {
            'title': 'QA Engineer',
            'description': 'Test products',
            'responsibilities': 'Own QA',
            'qualification': 'Any degree',
            'min_experience': 0,
            'max_experience': 3,
            'min_salary': 30000,
            'max_salary': 60000,
            'salary_type': 'Annual',
            'openings': 1,
            'job_type': Job.JobType.FULL_TIME,
            'work_mode': Job.WorkMode.REMOTE,
            'location': 'Remote',
            'application_deadline': timezone.localdate() + timedelta(days=20),
            'contact_email': 'jobs@example.com',
            'status': Job.Status.PENDING,
            'is_approved': True,
            'is_featured': True,
            'skill_text': 'Testing',
        })
        self.assertEqual(response.status_code, 302)
        created_job = Job.objects.get(title='QA Engineer')
        self.assertEqual(created_job.status, Job.Status.PENDING)
        self.assertFalse(created_job.is_approved)
        self.assertFalse(created_job.is_featured)

    def test_company_creation(self):
        hr = CustomUser.objects.create_user(username='companyhr', email='companyhr@example.com', password=self.password, role=CustomUser.Roles.HR)
        RecruiterProfile.objects.create(user=hr, full_name='Company HR')
        self.client.login(username='companyhr', password=self.password)
        response = self.client.get(reverse('companies:manage'))
        self.assertNotContains(response, 'Is verified:')
        response = self.client.post(reverse('companies:manage'), {
            'name': 'NewCo', 'company_name': 'NewCo', 'description': 'Hiring team',
            'city': 'Austin', 'country': 'USA', 'is_verified': 'on', 'is_approved': 'on',
        })
        self.assertEqual(response.status_code, 302)
        company = Company.objects.get(name='NewCo')
        self.assertFalse(company.is_verified)
        self.assertFalse(company.is_approved)

    def test_approved_company_detail_renders_and_pending_company_is_hidden(self):
        response = self.client.get(reverse('companies:detail', args=[self.company.pk]))
        self.assertEqual(response.status_code, 200)
        pending_hr = CustomUser.objects.create_user(
            username='detailpendinghr', email='detailpendinghr@example.com', password=self.password,
            role=CustomUser.Roles.HR,
        )
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Detail HR')
        pending_company = Company.objects.create(
            recruiter=pending_profile, name='Pending Detail Co', description='Pending company',
            city='Test City', country='Test Country', is_approved=False,
        )
        self.assertEqual(self.client.get(reverse('companies:detail', args=[pending_company.pk])).status_code, 404)

    def test_admin_job_approval(self):
        self.job.status = Job.Status.PENDING
        self.job.is_approved = False
        self.job.save()
        self.client.login(username='adminuser', password=self.password)
        response = self.client.post(reverse('dashboard:approve_job', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.ACTIVE)
        self.assertTrue(self.job.is_approved)

    def test_admin_cannot_approve_job_before_company_approval(self):
        pending_hr = CustomUser.objects.create_user(
            username='pendingjobapprovalhr', email='pendingjobapprovalhr@example.test', password=self.password,
            role=CustomUser.Roles.HR,
        )
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Job Approval HR')
        pending_company = Company.objects.create(
            recruiter=pending_profile, name='Pending Approval Company', description='Pending company',
            city='Test City', country='Test Country', is_approved=False,
        )
        pending_job = Job.objects.create(
            company=pending_company, recruiter=pending_hr, title='Pending Company Job', description='Pending job',
            job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE, location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=10), contact_email=pending_hr.email,
            status=Job.Status.PENDING, is_approved=False,
        )
        self.client.force_login(self.admin_user)
        response = self.client.post(reverse('dashboard:approve_job', args=[pending_job.pk]))
        self.assertRedirects(response, reverse('portal_admin:jobs'))
        pending_job.refresh_from_db()
        self.assertEqual(pending_job.status, Job.Status.PENDING)
        self.assertFalse(pending_job.is_approved)

    def test_admin_cannot_approve_expired_job(self):
        expired_job = Job.objects.create(
            company=self.company, recruiter=self.hr, title='Expired Pending Role', description='Expired role',
            job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE, location='Remote',
            application_deadline=timezone.localdate() - timedelta(days=1), contact_email=self.hr.email,
            status=Job.Status.PENDING, is_approved=False,
        )
        self.client.force_login(self.admin_user)
        response = self.client.post(reverse('dashboard:approve_job', args=[expired_job.pk]), follow=True)
        self.assertRedirects(response, reverse('portal_admin:jobs'))
        self.assertContains(response, 'Expired jobs cannot be approved')
        expired_job.refresh_from_db()
        self.assertEqual(expired_job.status, Job.Status.PENDING)
        self.assertFalse(expired_job.is_approved)

    def test_public_job_listing_search_and_filtering(self):
        response = self.client.get(reverse('jobs:list'), {'q': 'Django', 'category': self.category.pk, 'work_mode': Job.WorkMode.REMOTE})
        self.assertContains(response, 'Django Developer')

    def test_unapproved_job_detail_is_not_public(self):
        self.job.status = Job.Status.PENDING
        self.job.is_approved = False
        self.job.save(update_fields=['status', 'is_approved', 'updated_at'])

        response = self.client.get(reverse('jobs:detail', args=[self.job.pk]))

        self.assertEqual(response.status_code, 404)

    def test_unapproved_company_detail_is_not_public(self):
        pending_hr = CustomUser.objects.create_user(
            username='pendingcompany', email='pendingcompany@example.com', password=self.password,
            role=CustomUser.Roles.HR,
        )
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Company HR')
        pending_company = Company.objects.create(
            recruiter=pending_profile,
            name='Pending Company',
            description='Not approved for public listing',
            city='Test City',
            country='Test Country',
            is_approved=False,
            is_verified=False,
        )

        response = self.client.get(reverse('companies:detail', args=[pending_company.pk]))

        self.assertEqual(response.status_code, 404)

    def test_job_for_unapproved_company_is_not_public_or_applicable(self):
        pending_hr = CustomUser.objects.create_user(
            username='pendingjobcompany', email='pendingjobcompany@example.com', password=self.password,
            role=CustomUser.Roles.HR,
        )
        pending_profile = RecruiterProfile.objects.create(user=pending_hr, full_name='Pending Job Company HR')
        pending_company = Company.objects.create(
            recruiter=pending_profile,
            name='Pending Job Company',
            description='Not approved for public listing',
            city='Test City',
            country='Test Country',
            is_approved=False,
            is_verified=False,
        )
        pending_company_job = Job.objects.create(
            company=pending_company,
            recruiter=pending_hr,
            title='Private Pending Company Role',
            description='Should not be public',
            job_type=Job.JobType.FULL_TIME,
            work_mode=Job.WorkMode.REMOTE,
            location='Test City',
            application_deadline=timezone.localdate() + timedelta(days=10),
            contact_email='pending@example.test',
            status=Job.Status.ACTIVE,
            is_approved=True,
        )

        self.assertNotContains(self.client.get(reverse('jobs:list')), pending_company_job.title)
        self.assertEqual(self.client.get(reverse('jobs:detail', args=[pending_company_job.pk])).status_code, 404)

        self.client.login(username='employee', password=self.password)
        self.assertEqual(self.client.get(reverse('applications:apply', args=[pending_company_job.pk])).status_code, 404)

    def test_job_search_pagination_and_invalid_filter_fallback(self):
        for index in range(11):
            Job.objects.create(
                company=self.company, recruiter=self.hr, category=self.category,
                title=f'Fictional QA Role {index}', description='Test role',
                job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE,
                location='Test City', application_deadline=timezone.localdate() + timedelta(days=5),
                contact_email='qa@example.test', status=Job.Status.ACTIVE, is_approved=True,
            )
        response = self.client.get(reverse('jobs:list'), {'page': '2'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['jobs']), 2)
        response = self.client.get(reverse('jobs:list'), {'page': 'invalid', 'min_salary': '-1'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['jobs']), 10)

    def test_job_profile_edit_and_resume_validation(self):
        self.client.login(username='employee', password=self.password)
        profile_url = reverse('accounts:jobseeker_profile')
        invalid_upload = SimpleUploadedFile('resume.exe', b'fictional invalid upload')
        response = self.client.post(profile_url, {
            'full_name': 'Employee One Updated',
            'professional_title': 'QA Engineer',
            'city': 'Test City',
            'skill_text': 'Django, Quality Assurance',
            'resume': invalid_upload,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Resume must be a PDF, DOC, or DOCX file.')
        self.employee_profile.refresh_from_db()
        self.assertEqual(self.employee_profile.full_name, 'Employee One')

        mismatched_upload = SimpleUploadedFile('resume.pdf', b'not actually a PDF')
        response = self.client.post(profile_url, {
            'full_name': 'Employee One Updated',
            'professional_title': 'QA Engineer',
            'city': 'Test City',
            'skill_text': 'Django, Quality Assurance',
            'resume': mismatched_upload,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Resume file content does not match its extension.')

        with TemporaryDirectory() as media_root, TemporaryDirectory() as private_root:
            with override_settings(MEDIA_ROOT=media_root, PRIVATE_MEDIA_ROOT=private_root):
                valid_upload = SimpleUploadedFile('resume.pdf', b'%PDF-1.4 fictional profile resume')
                response = self.client.post(profile_url, {
                    'full_name': 'Employee One Updated',
                    'professional_title': 'QA Engineer',
                    'city': 'Test City',
                    'skill_text': 'Django, Quality Assurance',
                    'resume': valid_upload,
                })
                self.assertEqual(response.status_code, 302)
                self.employee_profile.refresh_from_db()
                self.assertEqual(self.employee_profile.full_name, 'Employee One Updated')
                self.assertTrue(self.employee_profile.resume.name.endswith('resume.pdf'))
                self.assertTrue(self.employee_profile.resume.storage.exists(self.employee_profile.resume.name))
                self.assertTrue((Path(private_root) / self.employee_profile.resume.name).is_file())
                self.assertFalse((Path(media_root) / self.employee_profile.resume.name).exists())
                with self.assertRaises(ValueError):
                    self.employee_profile.resume.url

    def test_profile_resume_legacy_fallback_and_access_permissions(self):
        with TemporaryDirectory() as media_root, TemporaryDirectory() as private_root:
            legacy_path = Path(media_root) / 'resumes' / 'legacy-resume.pdf'
            legacy_path.parent.mkdir(parents=True)
            legacy_path.write_bytes(b'%PDF-1.4 legacy candidate resume')
            with override_settings(MEDIA_ROOT=media_root, PRIVATE_MEDIA_ROOT=private_root):
                self.employee_profile.resume = 'resumes/legacy-resume.pdf'
                self.employee_profile.save(update_fields=['resume'])
                download_url = reverse('accounts:download_profile_resume', args=[self.employee_profile.pk])

                self.assertTrue(self.employee_profile.resume.storage.exists(self.employee_profile.resume.name))
                self.assertEqual(self.client.get('/media/resumes/legacy-resume.pdf').status_code, 404)
                self.assertEqual(self.client.get(download_url).status_code, 302)

                self.client.force_login(self.employee)
                response = self.client.get(download_url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 legacy candidate resume')
                response.close()
                self.client.logout()

                outsider = CustomUser.objects.create_user(
                    username='resumeoutsider', email='resumeoutsider@example.com', password=self.password,
                    role=CustomUser.Roles.EMPLOYEE,
                )
                self.client.force_login(outsider)
                self.assertEqual(self.client.get(download_url).status_code, 404)
                self.client.logout()

                self.client.force_login(self.hr)
                self.assertEqual(self.client.get(download_url).status_code, 404)
                JobApplication.objects.create(candidate=self.employee, job=self.job, resume='applications/resumes/legacy-application.pdf')
                response = self.client.get(download_url)
                self.assertEqual(response.status_code, 200)
                response.close()
                self.client.logout()

                self.client.force_login(self.admin_user)
                response = self.client.get(download_url)
                self.assertEqual(response.status_code, 200)
                response.close()

    def test_hr_job_lifecycle_and_job_ownership(self):
        second_hr = CustomUser.objects.create_user(
            username='secondhr', email='secondhr@example.test', password=self.password,
            role=CustomUser.Roles.HR, is_recruiter_verified=True,
        )
        self.client.login(username='secondhr', password=self.password)
        response = self.client.get(reverse('jobs:edit', args=[self.job.pk]))
        self.assertEqual(response.status_code, 404)
        self.client.logout()

        self.client.login(username='hr', password=self.password)
        response = self.client.get(reverse('jobs:toggle', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.ACTIVE)

        response = self.client.post(reverse('jobs:toggle', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, Job.Status.CLOSED)

        response = self.client.post(reverse('jobs:edit', args=[self.job.pk]), {
            'title': 'Updated Django Developer',
            'description': 'Fictional updated job description',
            'responsibilities': 'Test responsibilities',
            'qualification': 'Experience required',
            'min_experience': 1,
            'max_experience': 5,
            'min_salary': 50000,
            'max_salary': 90000,
            'salary_type': 'Annual',
            'openings': 1,
            'job_type': Job.JobType.FULL_TIME,
            'work_mode': Job.WorkMode.REMOTE,
            'location': 'Remote',
            'application_deadline': timezone.localdate() + timedelta(days=10),
            'contact_email': 'jobs@example.test',
            'status': Job.Status.ACTIVE,
            'is_approved': True,
            'skill_text': 'Django',
        })
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.title, 'Updated Django Developer')

        response = self.client.post(reverse('jobs:delete', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Job.objects.filter(pk=self.job.pk).exists())

    def test_application_and_duplicate_prevention(self):
        JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')
        with self.assertRaises(Exception):
            JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')

    def test_application_resume_is_not_publicly_accessible(self):
        with TemporaryDirectory() as media_root:
            resume_path = Path(media_root) / 'applications' / 'resumes' / 'private-resume.pdf'
            resume_path.parent.mkdir(parents=True)
            resume_path.write_bytes(b'%PDF-1.4 fictional test resume')
            with override_settings(MEDIA_ROOT=media_root):
                JobApplication.objects.create(candidate=self.employee, job=self.job, resume='applications/resumes/private-resume.pdf')
                response = self.client.get('/media/applications/resumes/private-resume.pdf')
                self.assertEqual(response.status_code, 404)
        self.assertNotEqual(response.status_code, 200)

    def test_application_resume_download_permissions(self):
        with TemporaryDirectory() as media_root:
            resume_path = Path(media_root) / 'applications' / 'resumes' / 'private-resume.pdf'
            resume_path.parent.mkdir(parents=True)
            resume_path.write_bytes(b'%PDF-1.4 fictional test resume')
            with override_settings(MEDIA_ROOT=media_root):
                application = JobApplication.objects.create(
                    candidate=self.employee,
                    job=self.job,
                    resume='applications/resumes/private-resume.pdf',
                )
                url = reverse('applications:download_resume', args=[application.pk])

                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)

                self.client.force_login(self.employee)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Disposition'], 'attachment; filename="private-resume.pdf"')
                response.close()
                self.client.logout()

                self.client.force_login(self.hr)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                response.close()
                self.client.logout()

                other_hr = CustomUser.objects.create_user(
                    username='otherresumehr', email='otherresumehr@example.com', password=self.password,
                    role=CustomUser.Roles.HR,
                )
                self.client.force_login(other_hr)
                self.assertEqual(self.client.get(url).status_code, 404)
                self.client.logout()

                unrelated = CustomUser.objects.create_user(
                    username='outsider', email='outsider@example.com', password=self.password,
                    role=CustomUser.Roles.EMPLOYEE,
                )
                self.client.force_login(unrelated)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                self.client.logout()

                self.client.force_login(self.admin_user)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                response.close()

    def test_application_resume_download_is_rate_limited(self):
        with TemporaryDirectory() as media_root, TemporaryDirectory() as private_root:
            resume_path = Path(media_root) / 'applications' / 'resumes' / 'limited-resume.pdf'
            resume_path.parent.mkdir(parents=True)
            resume_path.write_bytes(b'%PDF-1.4 rate limited test resume')
            with override_settings(MEDIA_ROOT=media_root, PRIVATE_MEDIA_ROOT=private_root):
                application = JobApplication.objects.create(
                    candidate=self.employee,
                    job=self.job,
                    resume='applications/resumes/limited-resume.pdf',
                )
                url = reverse('applications:download_resume', args=[application.pk])
                self.client.force_login(self.employee)
                for _ in range(60):
                    response = self.client.get(url)
                    try:
                        self.assertEqual(response.status_code, 200)
                    finally:
                        response.close()
                response = self.client.get(url)
                self.assertEqual(response.status_code, 429)
                response.close()

    def test_job_application_view_and_expired_prevention(self):
        self.client.login(username='employee', password=self.password)
        with TemporaryDirectory() as media_root, TemporaryDirectory() as private_root:
            with override_settings(MEDIA_ROOT=media_root, PRIVATE_MEDIA_ROOT=private_root):
                resume = SimpleUploadedFile('resume.pdf', b'%PDF-1.4 test')
                response = self.client.post(reverse('applications:apply', args=[self.job.pk]), {'resume': resume, 'cover_letter': 'I am interested.'})
                self.assertEqual(response.status_code, 302)
                application = JobApplication.objects.get(candidate=self.employee, job=self.job)
                self.assertTrue(application.resume.storage.location.startswith(str(private_root)))
                expired = Job.objects.create(company=self.company, recruiter=self.hr, title='Expired Role', description='Old', min_experience=1, max_experience=2, min_salary=1, max_salary=2, job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE, location='Remote', application_deadline=timezone.localdate() - timedelta(days=1), contact_email='jobs@example.com', status=Job.Status.ACTIVE, is_approved=True)
                response = self.client.post(reverse('applications:apply', args=[expired.pk]), {'resume': SimpleUploadedFile('resume.pdf', b'%PDF-1.4 test')})
                self.assertFalse(JobApplication.objects.filter(candidate=self.employee, job=expired).exists())

    def test_saved_jobs(self):
        SavedJob.objects.create(candidate=self.employee, job=self.job)
        self.client.login(username='employee', password=self.password)
        response = self.client.get(reverse('jobs:unsave', args=[self.job.pk]))
        self.assertTrue(SavedJob.objects.filter(candidate=self.employee, job=self.job).exists())
        response = self.client.post(reverse('jobs:unsave', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(SavedJob.objects.filter(candidate=self.employee, job=self.job).exists())

    def test_save_job_requires_post(self):
        self.client.login(username='employee', password=self.password)
        response = self.client.get(reverse('jobs:save', args=[self.job.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(SavedJob.objects.filter(candidate=self.employee, job=self.job).exists())
        self.client.post(reverse('jobs:save', args=[self.job.pk]))
        self.assertTrue(SavedJob.objects.filter(candidate=self.employee, job=self.job).exists())

    def test_hr_applicant_management_and_interview_scheduling(self):
        app = JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')
        self.client.login(username='hr', password=self.password)
        response = self.client.get(reverse('applications:applicants', args=[self.job.pk]))
        self.assertContains(response, 'Employee One')
        response = self.client.post(reverse('applications:detail', args=[app.pk]), {
            'status': JobApplication.Status.SHORTLISTED,
            'recruiter_note': 'Good fit',
            'interview_date': '',
            'interview_time': '',
            'interview_mode': '',
            'interview_link': '',
        })
        self.assertEqual(response.status_code, 302)
        app.refresh_from_db()
        self.assertEqual(app.status, JobApplication.Status.SHORTLISTED)
        response = self.client.post(reverse('applications:schedule_interview', args=[app.pk]), {
            'interview_date': timezone.localdate() + timedelta(days=3),
            'interview_time': '10:30',
            'interview_mode': Interview.Mode.ONLINE,
            'meeting_link': 'https://example.com/meet',
            'location': '',
            'instructions': 'Bring portfolio',
            'status': Interview.Status.SCHEDULED,
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Interview.objects.filter(application=app).exists())
        self.assertTrue(Notification.objects.filter(user=self.employee, notification_type=Notification.Types.INTERVIEW).exists())

    def test_hr_applicant_panel_filters_and_isolates_owned_jobs(self):
        own_application = JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')
        other_hr = CustomUser.objects.create_user(
            username='panelotherhr', email='panelotherhr@example.test', password=self.password,
            role=CustomUser.Roles.HR, is_recruiter_verified=True,
        )
        other_profile = RecruiterProfile.objects.create(user=other_hr, full_name='Other HR', is_verified=True, is_approved=True)
        other_company = Company.objects.create(
            recruiter=other_profile, name='Other Employer', description='Other employer',
            city='Other City', country='Test Country', is_approved=True, is_verified=True,
        )
        other_job = Job.objects.create(
            company=other_company, recruiter=other_hr, title='Private Other Job', description='Private role',
            job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE, location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=10), contact_email=other_hr.email,
            status=Job.Status.ACTIVE, is_approved=True,
        )
        JobApplication.objects.create(candidate=self.employee, job=other_job, resume='other.pdf')

        self.client.force_login(self.hr)
        response = self.client.get(reverse('hr:applicants'), {'q': 'Employee One', 'status': JobApplication.Status.APPLIED})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['applications']), [own_application])
        self.assertContains(response, self.job.title)
        self.assertNotContains(response, other_job.title)

        response = self.client.get(reverse('hr:applicants'), {'job': other_job.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['applications'].paginator.count, 0)

        self.client.force_login(self.employee)
        response = self.client.get(reverse('hr:applicants'))
        self.assertRedirects(response, reverse('employee:dashboard'))

    def test_hr_interview_panel_is_scoped_and_actions_work(self):
        application = JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')
        interview = Interview.objects.create(
            application=application, recruiter=self.hr, candidate=self.employee,
            interview_date=timezone.localdate() + timedelta(days=3), interview_time='10:00',
            interview_mode=Interview.Mode.ONLINE,
        )
        other_hr = CustomUser.objects.create_user(
            username='interviewotherhr', email='interviewotherhr@example.test', password=self.password,
            role=CustomUser.Roles.HR,
        )
        self.client.force_login(self.hr)
        response = self.client.get(reverse('hr:interviews'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['interviews']), [interview])
        self.assertContains(response, self.job.title)

        response = self.client.post(reverse('applications:interview_status', args=[interview.pk, Interview.Status.COMPLETED]))
        self.assertEqual(response.status_code, 302)
        interview.refresh_from_db()
        self.assertEqual(interview.status, Interview.Status.COMPLETED)

        self.client.force_login(other_hr)
        response = self.client.get(reverse('hr:interviews'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['interviews'].paginator.count, 0)

    def test_hr_dashboard_charts_use_only_recruiter_database_data(self):
        JobApplication.objects.create(
            candidate=self.employee, job=self.job, resume='own.pdf',
            status=JobApplication.Status.SHORTLISTED,
        )
        other_hr = CustomUser.objects.create_user(
            username='analyticsotherhr', email='analyticsotherhr@example.test', password=self.password,
            role=CustomUser.Roles.HR,
        )
        other_profile = RecruiterProfile.objects.create(user=other_hr, full_name='Analytics Other HR')
        other_company = Company.objects.create(
            recruiter=other_profile, name='Analytics Other Company', description='Other company',
            city='Other City', country='Test Country', is_approved=True,
        )
        other_job = Job.objects.create(
            company=other_company, recruiter=other_hr, title='Other Analytics Role', description='Other role',
            job_type=Job.JobType.FULL_TIME, work_mode=Job.WorkMode.REMOTE, location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=10), contact_email=other_hr.email,
            status=Job.Status.ACTIVE, is_approved=True,
        )
        JobApplication.objects.create(candidate=self.employee, job=other_job, resume='foreign.pdf')

        self.client.force_login(self.hr)
        response = self.client.get(reverse('hr:dashboard'))
        self.assertEqual(response.status_code, 200)
        status_data = {item['label']: item['total'] for item in response.context['application_status_chart']}
        self.assertEqual(status_data['Shortlisted'], 1)
        self.assertEqual(response.context['total_applications'], 1)
        self.assertEqual(sum(item['total'] for item in response.context['monthly_applications']), 1)

    def test_notification_ownership(self):
        other = CustomUser.objects.create_user(username='other', email='other@example.com', password=self.password, role=CustomUser.Roles.EMPLOYEE)
        Notification.objects.create(user=self.employee, title='Mine', message='Visible')
        Notification.objects.create(user=other, title='Other', message='Hidden')
        self.client.login(username='employee', password=self.password)
        response = self.client.get(reverse('notifications:list'))
        self.assertContains(response, 'Mine')
        self.assertNotContains(response, 'Other')

    def test_notification_read_actions_require_post(self):
        notification = Notification.objects.create(user=self.employee, title='Unread', message='Still unread')
        self.client.login(username='employee', password=self.password)
        response = self.client.get(reverse('notifications:mark_read', args=[notification.pk]))
        self.assertEqual(response.status_code, 302)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)
        self.client.post(reverse('notifications:mark_read', args=[notification.pk]))
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    def test_application_conversation_permissions_and_messaging(self):
        application = JobApplication.objects.create(candidate=self.employee, job=self.job, resume='sample.pdf')
        conversation = Conversation.objects.create(application=application, recruiter=self.hr, candidate=self.employee)
        url = reverse('notifications:conversation_detail', args=[conversation.pk])

        outsider = CustomUser.objects.create_user(
            username='messageoutsider', email='messageoutsider@example.test',
            password=self.password, role=CustomUser.Roles.EMPLOYEE,
        )
        self.client.force_login(outsider)
        response = self.client.get(url)
        self.assertRedirects(response, reverse('notifications:conversations'))
        self.assertFalse(Message.objects.filter(conversation=conversation).exists())

        self.client.force_login(self.employee)
        response = self.client.post(url, {'body': 'Fictional test message'})
        self.assertRedirects(response, url)
        message = Message.objects.get(conversation=conversation)
        self.assertEqual(message.sender, self.employee)
        self.assertTrue(Notification.objects.filter(user=self.hr, notification_type=Notification.Types.MESSAGE).exists())
