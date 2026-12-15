from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser, JobSeekerProfile, RecruiterProfile, Skill
from applications.models import Interview, JobApplication
from companies.models import Company
from jobs.models import Job

from .models import AssessmentAnswer, AssessmentAttempt, AssessmentOption, AssessmentQuestion, AssessmentTest


class AssessmentWorkflowTests(TestCase):
    password = 'Password123!'

    def setUp(self):
        self.hr = CustomUser.objects.create_user(
            username='hr',
            email='hr@example.test',
            password=self.password,
            role=CustomUser.Roles.HR,
            is_active=True,
            is_email_verified=True,
            is_recruiter_verified=True,
        )
        self.hr_profile = RecruiterProfile.objects.create(
            user=self.hr,
            full_name='HR User',
            is_verified=True,
            is_approved=True,
        )
        self.company = Company.objects.create(
            recruiter=self.hr_profile,
            name='Example Company',
            description='A test company',
            city='Remote',
            country='US',
            is_approved=True,
        )
        self.job = Job.objects.create(
            company=self.company,
            recruiter=self.hr,
            title='Engineer',
            description='Build software',
            job_type=Job.JobType.FULL_TIME,
            work_mode=Job.WorkMode.REMOTE,
            location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=30),
            contact_email='jobs@example.test',
            status=Job.Status.ACTIVE,
            is_approved=True,
        )
        self.skill = Skill.objects.create(name='Python')
        self.employee = self.create_employee('employee', 'employee@example.test')
        self.application = JobApplication.objects.create(
            candidate=self.employee,
            job=self.job,
            resume='applications/resumes/sample.pdf',
        )
        self.assessment = self.create_assessment()

    def create_employee(self, username, email):
        user = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=self.password,
            role=CustomUser.Roles.EMPLOYEE,
        )
        profile = JobSeekerProfile.objects.create(user=user, full_name=username.title())
        profile.skills.add(self.skill)
        return user

    def create_hr(self, username, email, approved):
        user = CustomUser.objects.create_user(
            username=username,
            email=email,
            password=self.password,
            role=CustomUser.Roles.HR,
            is_active=True,
            is_email_verified=True,
            is_recruiter_verified=approved,
        )
        profile = RecruiterProfile.objects.create(
            user=user,
            full_name=username.title(),
            is_verified=approved,
            is_approved=approved,
        )
        Company.objects.create(
            recruiter=profile,
            name=f'{username.title()} Assessment Company',
            description='A test company',
            city='Remote',
            country='US',
            is_approved=approved,
        )
        return user

    def create_hr_job_assessment_application(self, user, suffix):
        company = user.recruiter_profile.company
        job = Job.objects.create(
            company=company,
            recruiter=user,
            title=f'{suffix} Engineer',
            description='Build software',
            job_type=Job.JobType.FULL_TIME,
            work_mode=Job.WorkMode.REMOTE,
            location='Remote',
            application_deadline=timezone.localdate() + timedelta(days=30),
            contact_email=f'{suffix}@example.test',
            status=Job.Status.ACTIVE,
            is_approved=True,
        )
        assessment = self.create_assessment(
            job=job,
            created_by=user,
            title=f'{suffix} assessment',
        )
        application = JobApplication.objects.create(
            candidate=self.employee,
            job=job,
            resume='applications/resumes/authorization-test.pdf',
        )
        return job, assessment, application

    def create_assessment(self, **overrides):
        values = {
            'job': self.job,
            'created_by': self.hr,
            'title': 'Skills assessment',
            'description': 'A short assessment',
            'duration_minutes': 10,
            'total_marks': 2,
            'pass_marks': 1,
            'instructions': 'Choose the best answer.',
            'is_published': True,
        }
        values.update(overrides)
        assessment = AssessmentTest.objects.create(**values)
        question = AssessmentQuestion.objects.create(
            assessment=assessment,
            position=1,
            text='Which language is used here?',
            marks=2,
        )
        self.option_correct = AssessmentOption.objects.create(
            question=question,
            position=1,
            text='Python',
            is_correct=True,
        )
        self.option_wrong = AssessmentOption.objects.create(
            question=question,
            position=2,
            text='Ruby',
            is_correct=False,
        )
        return assessment

    def create_attempt(self, application=None, started_at=None):
        attempt = AssessmentAttempt.objects.create(
            assessment=self.assessment,
            application=application or self.application,
            started_at=started_at or timezone.now(),
        )
        return attempt

    def editor_payload(self, title='New assessment'):
        return {
            'job': str(self.job.pk),
            'title': title,
            'description': 'Assessment description',
            'duration_minutes': '15',
            'total_marks': '2',
            'pass_marks': '1',
            'instructions': 'Read carefully.',
            'questions-TOTAL_FORMS': '1',
            'questions-INITIAL_FORMS': '0',
            'questions-MIN_NUM_FORMS': '1',
            'questions-MAX_NUM_FORMS': '1000',
            'questions-0-text': 'A sample question?',
            'questions-0-marks': '2',
            'questions-0-option_1': 'Correct',
            'questions-0-option_2': 'Incorrect',
            'questions-0-correct_option': '1',
        }

    def test_hr_can_create_and_edit_test_and_other_hr_cannot_manage_it(self):
        self.client.force_login(self.hr)
        response = self.client.post(reverse('assessments:hr_new'), self.editor_payload())
        self.assertRedirects(response, reverse('assessments:hr_list'))
        created = AssessmentTest.objects.get(title='New assessment')
        self.assertEqual(created.job, self.job)
        self.assertEqual(created.questions.count(), 1)

        payload = self.editor_payload(title='Updated assessment')
        payload['questions-INITIAL_FORMS'] = '1'
        response = self.client.post(reverse('assessments:hr_edit', args=[created.pk]), payload)
        self.assertRedirects(response, reverse('assessments:hr_list'))
        created.refresh_from_db()
        self.assertEqual(created.title, 'Updated assessment')

        other_hr = self.create_hr('otherhr', 'otherhr@example.test', approved=True)
        self.client.force_login(other_hr)
        response = self.client.get(reverse('assessments:hr_edit', args=[created.pk]))
        self.assertEqual(response.status_code, 404)
        response = self.client.post(reverse('assessments:hr_new'), self.editor_payload('Foreign job test'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AssessmentTest.objects.filter(title='Foreign job test').exists())

    def test_employee_only_sees_assigned_questions_and_is_scoped_to_own_application(self):
        self.assertEqual(
            self.application.assessment_status,
            JobApplication.AssessmentStatus.PENDING,
        )
        self.client.force_login(self.employee)
        response = self.client.get(reverse(
            'assessments:employee_detail',
            args=[self.application.pk, self.assessment.pk],
        ))
        self.assertEqual(response.status_code, 200)
        start = self.client.post(reverse(
            'assessments:employee_start',
            args=[self.application.pk, self.assessment.pk],
        ))
        self.assertEqual(start.status_code, 302)
        self.application.refresh_from_db()
        self.assertEqual(
            self.application.assessment_status,
            JobApplication.AssessmentStatus.IN_PROGRESS,
        )
        attempt = AssessmentAttempt.objects.get(application=self.application)
        response = self.client.get(reverse('assessments:employee_take', args=[attempt.pk]))
        self.assertContains(response, 'Which language is used here?')
        self.assertContains(response, 'Python')
        self.assertNotContains(response, 'is_correct')
        self.assertNotContains(response, 'data-correct')

        other_employee = self.create_employee('other', 'other@example.test')
        other_application = JobApplication.objects.create(
            candidate=other_employee,
            job=self.job,
            resume='applications/resumes/other.pdf',
        )
        response = self.client.get(reverse(
            'assessments:employee_detail',
            args=[other_application.pk, self.assessment.pk],
        ))
        self.assertEqual(response.status_code, 404)

    def test_dashboard_and_test_pages_display_application_scoped_invitation(self):
        self.client.force_login(self.hr)
        self.assertEqual(self.client.get(reverse('assessments:hr_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('assessments:hr_new')).status_code, 200)

        self.client.force_login(self.employee)
        dashboard = self.client.get(reverse('employee:dashboard'))
        self.assertContains(dashboard, 'Skills assessment')
        self.assertContains(dashboard, 'Assessment tests')
        listing = self.client.get(reverse('assessments:employee_list'))
        self.assertContains(listing, 'Skills assessment')
        self.assertEqual(
            self.client.get(reverse('assessments:hr_list')).status_code,
            302,
        )

    def test_submission_scores_server_side_passes_and_prevents_duplicate_submission(self):
        self.client.force_login(self.employee)
        start = self.client.post(reverse(
            'assessments:employee_start',
            args=[self.application.pk, self.assessment.pk],
        ))
        self.assertEqual(start.status_code, 302)
        attempt = AssessmentAttempt.objects.get(application=self.application, assessment=self.assessment)

        response = self.client.post(reverse('assessments:employee_take', args=[attempt.pk]), {
            'question_id': str(self.assessment.questions.get().pk),
            'selected_option': str(self.option_correct.pk),
            'submit_test': '1',
            'target_question': '1',
            'score': '999',
            'passed': 'true',
        })
        self.assertRedirects(response, reverse('assessments:employee_result', args=[attempt.pk]))
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 2)
        self.assertTrue(attempt.passed)
        self.assertEqual(attempt.status, AssessmentAttempt.Status.SUBMITTED)
        self.assertEqual(AssessmentAnswer.objects.filter(attempt=attempt).count(), 1)
        self.application.refresh_from_db()
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.PASSED)
        self.assertEqual(self.application.status, JobApplication.Status.APPLIED)

        self.client.post(reverse('assessments:employee_take', args=[attempt.pk]), {
            'question_id': str(self.assessment.questions.get().pk),
            'selected_option': str(self.option_wrong.pk),
            'submit_test': '1',
        })
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 2)
        self.assertEqual(AssessmentAttempt.objects.filter(application=self.application).count(), 1)

    def test_selected_answer_can_be_saved_without_submitting(self):
        attempt = self.create_attempt()
        self.client.force_login(self.employee)
        response = self.client.post(reverse('assessments:employee_take', args=[attempt.pk]), {
            'question_id': str(self.assessment.questions.get().pk),
            'selected_option': str(self.option_correct.pk),
            'save_only': '1',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'saved': True})
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, AssessmentAttempt.Status.IN_PROGRESS)
        self.assertIsNone(attempt.score)
        self.assertEqual(attempt.answers.get().selected_option, self.option_correct)

    def test_wrong_answer_fails_and_another_employee_cannot_read_attempt_result(self):
        attempt = self.create_attempt()
        self.client.force_login(self.employee)
        response = self.client.post(reverse('assessments:employee_take', args=[attempt.pk]), {
            'question_id': str(self.assessment.questions.get().pk),
            'selected_option': str(self.option_wrong.pk),
            'submit_test': '1',
        })
        self.assertRedirects(response, reverse('assessments:employee_result', args=[attempt.pk]))
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, 0)
        self.assertFalse(attempt.passed)
        self.application.refresh_from_db()
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.FAILED)
        self.assertEqual(self.application.status, JobApplication.Status.APPLIED)

        other_employee = self.create_employee('other', 'other@example.test')
        self.client.force_login(other_employee)
        response = self.client.get(reverse('assessments:employee_result', args=[attempt.pk]))
        self.assertEqual(response.status_code, 404)

    def test_expired_attempt_is_automatically_submitted_with_saved_answers(self):
        attempt = self.create_attempt(started_at=timezone.now() - timedelta(minutes=11))
        question = self.assessment.questions.get()
        AssessmentAnswer.objects.create(
            attempt=attempt,
            question=question,
            selected_option=self.option_correct,
        )
        self.client.force_login(self.employee)
        response = self.client.get(reverse('assessments:employee_take', args=[attempt.pk]))
        self.assertRedirects(response, reverse('assessments:employee_result', args=[attempt.pk]))
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, AssessmentAttempt.Status.TIMED_OUT)
        self.assertEqual(attempt.score, 2)
        self.assertTrue(attempt.passed)
        self.application.refresh_from_db()
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.PASSED)

        failing_employee = self.create_employee('expiredfail', 'expiredfail@example.test')
        failing_application = JobApplication.objects.create(
            candidate=failing_employee,
            job=self.job,
            resume='applications/resumes/expiredfail.pdf',
        )
        failing_attempt = AssessmentAttempt.objects.create(
            assessment=self.assessment,
            application=failing_application,
            started_at=timezone.now() - timedelta(minutes=11),
        )
        AssessmentAnswer.objects.create(
            attempt=failing_attempt,
            question=question,
            selected_option=self.option_wrong,
        )
        self.client.force_login(failing_employee)
        response = self.client.get(reverse('assessments:employee_take', args=[failing_attempt.pk]))
        self.assertRedirects(response, reverse('assessments:employee_result', args=[failing_attempt.pk]))
        failing_attempt.refresh_from_db()
        failing_application.refresh_from_db()
        self.assertEqual(failing_attempt.status, AssessmentAttempt.Status.TIMED_OUT)
        self.assertFalse(failing_attempt.passed)
        self.assertEqual(failing_application.assessment_status, JobApplication.AssessmentStatus.FAILED)

    def test_hr_results_filter_by_result_score_and_candidate_skill(self):
        attempt = self.create_attempt()
        attempt.status = AssessmentAttempt.Status.SUBMITTED
        attempt.submitted_at = timezone.now()
        attempt.score = 2
        attempt.passed = True
        attempt.save()
        self.client.force_login(self.hr)
        response = self.client.get(reverse('assessments:hr_results'), {
            'job': str(self.job.pk),
            'test': str(self.assessment.pk),
            'result': 'passed',
            'status': AssessmentAttempt.Status.SUBMITTED,
            'score_min': '2',
            'skill': 'Python',
            'ordering': 'highest',
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'employee@example.test')
        self.assertEqual([row['attempt'] for row in response.context['results']], [attempt])

        response = self.client.get(reverse('assessments:hr_results'), {'result': 'failed'})
        self.assertEqual(list(response.context['results']), [])

        other_employee = self.create_employee('awaiting', 'awaiting@example.test')
        JobApplication.objects.create(
            candidate=other_employee,
            job=self.job,
            resume='applications/resumes/awaiting.pdf',
        )
        response = self.client.get(reverse('assessments:hr_results'), {'status': 'not_started'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['results']), 1)
        self.assertEqual(response.context['results'][0]['application'].candidate, other_employee)

    def test_hr_can_publish_and_explicitly_enable_retakes(self):
        self.assessment.is_published = False
        self.assessment.save(update_fields=['is_published', 'updated_at'])
        self.client.force_login(self.hr)
        response = self.client.post(reverse('assessments:hr_publish', args=[self.assessment.pk]))
        self.assertRedirects(response, reverse('assessments:hr_list'))
        self.assessment.refresh_from_db()
        self.assertTrue(self.assessment.is_published)

        first_attempt = self.create_attempt()
        first_attempt.status = AssessmentAttempt.Status.SUBMITTED
        first_attempt.score = 2
        first_attempt.passed = True
        first_attempt.submitted_at = timezone.now()
        first_attempt.save()
        self.application.status = JobApplication.Status.SHORTLISTED
        self.application.assessment_status = JobApplication.AssessmentStatus.PASSED
        self.application.save(update_fields=['status', 'assessment_status', 'updated_at'])
        response = self.client.post(reverse('assessments:hr_retakes', args=[self.assessment.pk]))
        self.assertRedirects(response, reverse('assessments:hr_list'))
        self.assessment.refresh_from_db()
        self.assertTrue(self.assessment.allow_retakes)

        self.client.force_login(self.employee)
        response = self.client.post(reverse(
            'assessments:employee_start',
            args=[self.application.pk, self.assessment.pk],
        ))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            AssessmentAttempt.objects.filter(application=self.application, assessment=self.assessment).count(),
            2,
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.IN_PROGRESS)
        self.assertEqual(self.application.status, JobApplication.Status.SHORTLISTED)
        retake = AssessmentAttempt.objects.get(application=self.application, attempt_number=2)
        self.client.post(reverse('assessments:employee_take', args=[retake.pk]), {
            'question_id': str(self.assessment.questions.get().pk),
            'selected_option': str(self.option_wrong.pk),
            'submit_test': '1',
        })
        self.application.refresh_from_db()
        first_attempt.refresh_from_db()
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.FAILED)
        self.assertEqual(self.application.status, JobApplication.Status.SHORTLISTED)
        self.assertEqual(first_attempt.score, 2)
        self.assertTrue(first_attempt.passed)

    def test_hr_applicant_lists_filter_assessment_status_and_preserve_job_ownership(self):
        self.application.assessment_status = JobApplication.AssessmentStatus.PASSED
        self.application.status = JobApplication.Status.SHORTLISTED
        self.application.save(update_fields=['assessment_status', 'status', 'updated_at'])
        applications_by_assessment_status = {
            JobApplication.AssessmentStatus.PASSED: self.application,
        }
        for index, assessment_status in enumerate((
            JobApplication.AssessmentStatus.PENDING,
            JobApplication.AssessmentStatus.IN_PROGRESS,
            JobApplication.AssessmentStatus.FAILED,
        )):
            candidate = self.create_employee(
                f'status{index}',
                f'status{index}@example.test',
            )
            application = JobApplication.objects.create(
                candidate=candidate,
                job=self.job,
                resume=f'applications/resumes/status{index}.pdf',
                assessment_status=assessment_status,
            )
            applications_by_assessment_status[assessment_status] = application
        self.client.force_login(self.hr)

        for assessment_status, application in applications_by_assessment_status.items():
            response = self.client.get(reverse('hr:applicants'), {
                'assessment_status': assessment_status,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(list(response.context['applications']), [application])

            response = self.client.get(
                reverse('applications:applicants', args=[self.job.pk]),
                {'assessment_status': assessment_status},
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(list(response.context['applications']), [application])
        self.assertContains(response, 'Failed')

        response = self.client.get(
            reverse('applications:detail', args=[self.application.pk]),
        )
        self.assertContains(response, 'Assessment status:')
        self.assertContains(response, 'Passed')
        response = self.client.post(reverse('applications:detail', args=[self.application.pk]), {
            'status': JobApplication.Status.REJECTED,
            'recruiter_note': 'Not selected',
            'interview_date': '',
            'interview_time': '',
            'interview_mode': '',
            'interview_link': '',
        })
        self.assertRedirects(response, reverse('applications:detail', args=[self.application.pk]))
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, JobApplication.Status.REJECTED)
        self.assertEqual(self.application.assessment_status, JobApplication.AssessmentStatus.PASSED)

        other_hr = self.create_hr('otherhr', 'otherhr@example.test', approved=True)
        self.client.force_login(other_hr)
        response = self.client.get(reverse('hr:applicants'))
        self.assertEqual(list(response.context['applications']), [])
        response = self.client.get(reverse('applications:applicants', args=[self.job.pk]))
        self.assertEqual(response.status_code, 404)

    def test_pending_and_rejected_hr_cannot_access_assessments_or_candidate_records(self):
        for username in ('pendinghr', 'rejectedhr'):
            with self.subTest(hr_status=username):
                user = self.create_hr(
                    username,
                    f'{username}@example.test',
                    approved=False,
                )
                job, assessment, application = self.create_hr_job_assessment_application(user, username)
                interview = Interview.objects.create(
                    application=application,
                    recruiter=user,
                    candidate=self.employee,
                    interview_date=timezone.localdate() + timedelta(days=2),
                    interview_time='10:00',
                    interview_mode=Interview.Mode.ONLINE,
                )
                self.client.force_login(user)

                assessment_pages = (
                    ('assessments:hr_list', ()),
                    ('assessments:hr_new', ()),
                    ('assessments:hr_edit', (assessment.pk,)),
                    ('assessments:hr_results', ()),
                )
                for route, args in assessment_pages:
                    response = self.client.get(reverse(route, args=args or None))
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(response.url, reverse('hr:approval_pending'))

                for route in ('hr_publish', 'hr_retakes', 'hr_delete'):
                    response = self.client.post(reverse(f'assessments:{route}', args=[assessment.pk]))
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(response.url, reverse('hr:approval_pending'))

                candidate_pages = (
                    ('hr:applicants', ()),
                    ('applications:applicants', (job.pk,)),
                    ('hr:interviews', ()),
                    ('applications:schedule_interview', (application.pk,)),
                )
                for route, args in candidate_pages:
                    response = self.client.get(reverse(route, args=args or None))
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(response.url, reverse('hr:approval_pending'))

                detail_url = reverse('applications:detail', args=[application.pk])
                response = self.client.get(detail_url)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse('hr:approval_pending'))
                response = self.client.post(detail_url, {'status': JobApplication.Status.REJECTED})
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse('hr:approval_pending'))

                response = self.client.post(reverse(
                    'applications:interview_status',
                    args=[interview.pk, Interview.Status.CANCELLED],
                ))
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response.url, reverse('hr:approval_pending'))
                response = self.client.get(reverse(
                    'applications:download_resume',
                    args=[application.pk],
                ))
                self.assertEqual(response.status_code, 404)
                response = self.client.get(reverse(
                    'accounts:download_profile_resume',
                    args=[self.employee.jobseeker_profile.pk],
                ))
                self.assertEqual(response.status_code, 404)

                assessment.refresh_from_db()
                application.refresh_from_db()
                interview.refresh_from_db()
                self.assertTrue(AssessmentTest.objects.filter(pk=assessment.pk).exists())
                self.assertTrue(assessment.is_published)
                self.assertFalse(assessment.allow_retakes)
                self.assertEqual(application.status, JobApplication.Status.APPLIED)
                self.assertEqual(interview.status, Interview.Status.SCHEDULED)

    def test_only_approved_hr_accesses_assessment_management(self):
        self.client.force_login(self.hr)
        self.assertEqual(self.client.get(reverse('assessments:hr_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('assessments:hr_results')).status_code, 200)

        admin = CustomUser.objects.create_user(
            username='admin',
            email='admin@example.test',
            password=self.password,
            role=CustomUser.Roles.ADMIN,
            is_staff=True,
            is_email_verified=True,
        )
        self.client.force_login(admin)
        response = self.client.get(reverse('assessments:hr_list'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('portal_admin:dashboard'))
        self.assertEqual(self.client.get(reverse('portal_admin:dashboard')).status_code, 200)

        self.client.force_login(self.employee)
        response = self.client.get(reverse('assessments:hr_list'))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('employee:dashboard'))
        self.assertEqual(self.client.get(reverse('assessments:employee_list')).status_code, 200)

    def test_job_with_attempt_history_cannot_be_deleted(self):
        self.create_attempt()
        self.client.force_login(self.hr)
        response = self.client.post(reverse('jobs:delete', args=[self.job.pk]))
        self.assertRedirects(response, reverse('jobs:recruiter_jobs'))
        self.assertTrue(Job.objects.filter(pk=self.job.pk).exists())
