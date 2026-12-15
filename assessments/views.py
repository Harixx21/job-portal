from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q
from django.forms import formset_factory
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import CustomUser
from accounts.views import approved_hr_required, employee_required
from applications.models import JobApplication
from jobs.models import Job

from .forms import AssessmentQuestionForm, AssessmentTestForm
from .models import AssessmentAnswer, AssessmentAttempt, AssessmentOption, AssessmentQuestion, AssessmentTest


def _questions_initial(test):
    initial = []
    for question in test.questions.prefetch_related('options'):
        options = list(question.options.all())
        correct_option = next((str(index) for index, option in enumerate(options, start=1) if option.is_correct), '1')
        row = {
            'text': question.text,
            'marks': question.marks,
            'correct_option': correct_option,
        }
        row.update({f'option_{index}': option.text for index, option in enumerate(options, start=1)})
        initial.append(row)
    return initial


def _assessment_readiness_error(test):
    questions = list(test.questions.prefetch_related('options'))
    if not questions:
        return 'Add at least one question before publishing.'
    if sum(question.marks for question in questions) != test.total_marks:
        return 'Question marks must add up to the test total marks.'
    for question in questions:
        options = list(question.options.all())
        if len(options) < 2:
            return f'Question {question.position} needs at least two options.'
        if sum(option.is_correct for option in options) != 1:
            return f'Question {question.position} must have exactly one correct option.'
    return ''


@approved_hr_required
def hr_test_list(request):
    tests = AssessmentTest.objects.filter(job__recruiter=request.user).select_related('job', 'job__company')
    return render(request, 'assessments/hr_test_list.html', {'tests': tests})


@approved_hr_required
def hr_test_edit(request, test_id=None):
    test = None
    initial_questions = []
    if test_id is not None:
        test = get_object_or_404(AssessmentTest, pk=test_id, job__recruiter=request.user)
        if test.attempts.exists():
            messages.error(request, 'This test cannot be edited after a candidate has started an attempt.')
            return redirect('assessments:hr_list')
        initial_questions = _questions_initial(test)

    form = AssessmentTestForm(request.POST or None, instance=test, user=request.user)
    if test:
        form.fields['job'].initial = test.job_id
    question_formset_class = formset_factory(
        AssessmentQuestionForm,
        extra=1 if test is None else 0,
        can_delete=True,
        min_num=1,
        validate_min=True,
    )
    question_formset = question_formset_class(
        request.POST or None,
        initial=initial_questions,
        prefix='questions',
    )
    form_valid = form.is_valid() if request.method == 'POST' else False
    questions_valid = question_formset.is_valid() if request.method == 'POST' else False
    if request.method == 'POST' and form_valid and questions_valid:
        question_forms = [
            question_form for question_form in question_formset
            if question_form.cleaned_data and not question_form.cleaned_data.get('DELETE')
            and question_form.cleaned_data.get('text')
        ]
        questions_total = sum(question_form.cleaned_data['marks'] for question_form in question_forms)
        if questions_total != form.cleaned_data['total_marks']:
            form.add_error('total_marks', 'Question marks must add up to the test total marks.')
        elif not question_forms:
            form.add_error(None, 'Add at least one question.')
        else:
            with transaction.atomic():
                saved_test = form.save(commit=False)
                saved_test.created_by = saved_test.created_by or request.user
                saved_test.full_clean(exclude=['created_by'])
                saved_test.save()
                saved_test.questions.all().delete()
                for position, question_form in enumerate(question_forms, start=1):
                    question = AssessmentQuestion.objects.create(
                        assessment=saved_test,
                        position=position,
                        text=question_form.cleaned_data['text'],
                        marks=question_form.cleaned_data['marks'],
                    )
                    correct_position = int(question_form.cleaned_data['correct_option'])
                    for option_position in range(1, 7):
                        option_text = question_form.cleaned_data.get(f'option_{option_position}', '').strip()
                        if option_text:
                            AssessmentOption.objects.create(
                                question=question,
                                position=option_position,
                                text=option_text,
                                is_correct=option_position == correct_position,
                            )
            messages.success(request, 'Assessment test saved.')
            return redirect('assessments:hr_list')

    return render(request, 'assessments/test_form.html', {
        'form': form,
        'question_formset': question_formset,
        'test': test,
    })


@approved_hr_required
@require_POST
def hr_test_publish(request, test_id):
    test = get_object_or_404(AssessmentTest, pk=test_id, job__recruiter=request.user)
    if test.is_published:
        test.is_published = False
        test.save(update_fields=['is_published', 'updated_at'])
        messages.success(request, 'Assessment test unpublished.')
    else:
        error = _assessment_readiness_error(test)
        if error:
            messages.error(request, error)
        else:
            test.is_published = True
            test.save(update_fields=['is_published', 'updated_at'])
            messages.success(request, 'Assessment test published.')
    return redirect('assessments:hr_list')


@approved_hr_required
@require_POST
def hr_test_retakes(request, test_id):
    test = get_object_or_404(AssessmentTest, pk=test_id, job__recruiter=request.user)
    test.allow_retakes = not test.allow_retakes
    test.save(update_fields=['allow_retakes', 'updated_at'])
    messages.success(
        request,
        'Retakes enabled for this test.' if test.allow_retakes else 'Retakes disabled for this test.',
    )
    return redirect('assessments:hr_list')


@approved_hr_required
@require_POST
def hr_test_delete(request, test_id):
    test = get_object_or_404(AssessmentTest, pk=test_id, job__recruiter=request.user)
    if test.attempts.exists():
        test.is_published = False
        test.archived_at = timezone.now()
        test.save(update_fields=['is_published', 'archived_at', 'updated_at'])
        messages.success(request, 'Test archived so existing candidate results are preserved.')
    else:
        test.delete()
        messages.success(request, 'Assessment test deleted.')
    return redirect('assessments:hr_list')


@approved_hr_required
def hr_results(request):
    tests = AssessmentTest.objects.filter(job__recruiter=request.user).filter(
        Q(is_published=True, archived_at__isnull=True) | Q(attempts__isnull=False)
    ).distinct().select_related('job')
    job_id = request.GET.get('job', '')
    test_id = request.GET.get('test', '')
    result = request.GET.get('result', '')
    attempt_status = request.GET.get('status', '')
    skill = request.GET.get('skill', '').strip()
    score_min = request.GET.get('score_min', '').strip()
    score_max = request.GET.get('score_max', '').strip()

    if job_id.isdigit():
        tests = tests.filter(job_id=job_id)
    if test_id.isdigit():
        tests = tests.filter(pk=test_id)

    attempt_prefetch = Prefetch(
        'attempts',
        queryset=AssessmentAttempt.objects.select_related('application').order_by('-attempt_number'),
        to_attr='result_attempts',
    )
    test_prefetch = Prefetch(
        'job__assessment_tests',
        queryset=tests.prefetch_related(attempt_prefetch),
        to_attr='result_tests',
    )
    applications = JobApplication.objects.filter(job__assessment_tests__in=tests)
    if job_id.isdigit():
        applications = applications.filter(job_id=job_id)
    if skill:
        applications = applications.filter(
            Q(candidate__jobseeker_profile__skills__name__icontains=skill)
            | Q(candidate__jobseeker_profile__candidate_skills__skill__name__icontains=skill)
        ).distinct()
    applications = applications.select_related(
        'candidate',
        'candidate__jobseeker_profile',
        'job',
        'job__company',
    ).prefetch_related(
        'candidate__jobseeker_profile__skills',
        'candidate__jobseeker_profile__candidate_skills__skill',
        test_prefetch,
    ).distinct()

    rows = []
    for application in applications:
        for test in application.job.result_tests:
            if test_id.isdigit() and test.pk != int(test_id):
                continue
            attempt = next(
                (item for item in test.result_attempts if item.application_id == application.pk),
                None,
            )
            status = attempt.status if attempt else 'not_started'
            if attempt_status and attempt_status != status:
                continue
            if result == 'passed' and (not attempt or not attempt.passed):
                continue
            if result == 'failed' and (not attempt or attempt.passed is not False):
                continue
            if score_min.isdigit() and (not attempt or attempt.score is None or attempt.score < int(score_min)):
                continue
            if score_max.isdigit() and (not attempt or attempt.score is None or attempt.score > int(score_max)):
                continue
            rows.append({
                'application': application,
                'assessment': test,
                'attempt': attempt,
                'status': status,
                'status_label': attempt.get_status_display() if attempt else 'Not started',
                'score': attempt.score if attempt else None,
                'passed': attempt.passed if attempt else None,
                'percentage': attempt.percentage if attempt else None,
                'submitted_at': attempt.submitted_at if attempt else None,
                'completion_seconds': attempt.completion_seconds if attempt else None,
                'attempt_number': attempt.attempt_number if attempt else None,
            })
    if request.GET.get('ordering') == 'highest':
        rows.sort(key=lambda row: (row['score'] is None, -(row['score'] or 0)))

    page = Paginator(rows, 25).get_page(request.GET.get('page'))

    return render(request, 'assessments/hr_results.html', {
        'results': page,
        'page_obj': page,
        'jobs': Job.objects.filter(recruiter=request.user).order_by('title'),
        'tests': AssessmentTest.objects.filter(job__recruiter=request.user).order_by('title'),
        'statuses': [('not_started', 'Not started'), *AssessmentAttempt.Status.choices],
    })


def _employee_assessment_rows(candidate):
    attempt_prefetch = Prefetch(
        'attempts',
        queryset=AssessmentAttempt.objects.filter(application__candidate=candidate).order_by('-attempt_number'),
        to_attr='candidate_attempts',
    )
    test_prefetch = Prefetch(
        'job__assessment_tests',
        queryset=AssessmentTest.objects.filter(
            Q(is_published=True, archived_at__isnull=True)
            | Q(attempts__application__candidate=candidate)
        ).distinct().prefetch_related(attempt_prefetch),
        to_attr='published_assessments',
    )
    applications = JobApplication.objects.filter(candidate=candidate).filter(
        Q(job__assessment_tests__is_published=True, job__assessment_tests__archived_at__isnull=True)
        | Q(
            job__assessment_tests__attempts__application__candidate=candidate,
            job__assessment_tests__attempts__status=AssessmentAttempt.Status.IN_PROGRESS,
        )
    ).select_related('job', 'job__company').prefetch_related(test_prefetch).distinct()

    rows = []
    for application in applications:
        for test in application.job.published_assessments:
            attempt = next(
                (item for item in test.candidate_attempts if item.application_id == application.pk),
                None,
            )
            rows.append({'application': application, 'test': test, 'attempt': attempt})
    return rows


@employee_required
def employee_test_list(request):
    return render(request, 'assessments/employee_list.html', {
        'assessment_rows': _employee_assessment_rows(request.user),
    })


@employee_required
def employee_test_detail(request, application_id, test_id):
    application = get_object_or_404(
        JobApplication.objects.select_related('job', 'job__company'),
        pk=application_id,
        candidate=request.user,
        job__assessment_tests__pk=test_id,
    )
    test = get_object_or_404(AssessmentTest, pk=test_id, job=application.job)
    latest_attempt = test.attempts.filter(application=application).order_by('-attempt_number').first()
    if (not test.is_published or test.archived_at) and not latest_attempt:
        raise Http404
    return render(request, 'assessments/employee_detail.html', {
        'application': application,
        'test': test,
        'attempt': latest_attempt,
        'can_retake': bool(
            latest_attempt
            and test.allow_retakes
            and test.is_published
            and not test.archived_at
        ),
    })


@employee_required
@require_POST
def employee_test_start(request, application_id, test_id):
    with transaction.atomic():
        application = get_object_or_404(
            JobApplication.objects.select_for_update().select_related('job'),
            pk=application_id,
            candidate=request.user,
            job__assessment_tests__pk=test_id,
        )
        test = get_object_or_404(AssessmentTest, pk=test_id, job=application.job)
        latest = AssessmentAttempt.objects.filter(
            application=application,
            assessment=test,
        ).order_by('-attempt_number').first()
        if latest and latest.status == AssessmentAttempt.Status.IN_PROGRESS:
            if timezone.now() >= latest.deadline:
                _finalize_attempt(latest, timed_out=True)
            else:
                application.assessment_status = JobApplication.AssessmentStatus.IN_PROGRESS
                application.save(update_fields=['assessment_status', 'updated_at'])
                return redirect('assessments:employee_take', attempt_id=latest.pk)
        if latest and not test.allow_retakes:
            return redirect('assessments:employee_result', attempt_id=latest.pk)
        if not test.is_published or test.archived_at:
            if latest:
                return redirect('assessments:employee_result', attempt_id=latest.pk)
            raise Http404
        attempt_number = latest.attempt_number + 1 if latest else 1
        try:
            with transaction.atomic():
                attempt = AssessmentAttempt.objects.create(
                    assessment=test,
                    application=application,
                    attempt_number=attempt_number,
                )
        except IntegrityError:
            latest = AssessmentAttempt.objects.filter(
                assessment=test,
                application=application,
            ).order_by('-attempt_number').first()
            if latest and latest.status == AssessmentAttempt.Status.IN_PROGRESS:
                application.assessment_status = JobApplication.AssessmentStatus.IN_PROGRESS
                application.save(update_fields=['assessment_status', 'updated_at'])
                return redirect('assessments:employee_take', attempt_id=latest.pk)
            if not latest or not test.allow_retakes:
                if latest:
                    return redirect('assessments:employee_result', attempt_id=latest.pk)
                raise
            attempt = AssessmentAttempt.objects.create(
                assessment=test,
                application=application,
                attempt_number=latest.attempt_number + 1,
            )
        application.assessment_status = JobApplication.AssessmentStatus.IN_PROGRESS
        application.save(update_fields=['assessment_status', 'updated_at'])
    return redirect('assessments:employee_take', attempt_id=attempt.pk)


def _finalize_attempt(attempt, timed_out=False):
    with transaction.atomic():
        application = JobApplication.objects.select_for_update().get(pk=attempt.application_id)
        attempt = AssessmentAttempt.objects.select_for_update().select_related('assessment').get(pk=attempt.pk)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return attempt
        score = 0
        for answer in attempt.answers.select_related('question', 'selected_option'):
            if answer.selected_option_id and answer.selected_option.is_correct:
                score += answer.question.marks
        attempt.status = AssessmentAttempt.Status.TIMED_OUT if timed_out else AssessmentAttempt.Status.SUBMITTED
        attempt.submitted_at = attempt.deadline if timed_out else timezone.now()
        attempt.score = score
        attempt.passed = score >= attempt.assessment.pass_marks
        attempt.save(update_fields=['status', 'submitted_at', 'score', 'passed'])
        latest_attempt = AssessmentAttempt.objects.filter(
            application=application,
        ).order_by('-started_at', '-pk').first()
        if latest_attempt and latest_attempt.pk == attempt.pk:
            application.assessment_status = (
                JobApplication.AssessmentStatus.PASSED
                if attempt.passed
                else JobApplication.AssessmentStatus.FAILED
            )
            application.save(update_fields=['assessment_status', 'updated_at'])
        return attempt


def _owned_attempt(attempt_id, candidate):
    return get_object_or_404(
        AssessmentAttempt.objects.select_related('assessment', 'application'),
        pk=attempt_id,
        application__candidate=candidate,
    )


@employee_required
def employee_test_take(request, attempt_id):
    attempt = _owned_attempt(attempt_id, request.user)
    if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
        return redirect('assessments:employee_result', attempt_id=attempt.pk)
    if timezone.now() >= attempt.deadline:
        _finalize_attempt(attempt, timed_out=True)
        messages.info(request, 'The test time expired and your saved answers were submitted.')
        return redirect('assessments:employee_result', attempt_id=attempt.pk)

    questions = list(attempt.assessment.questions.prefetch_related('options').all())
    if request.method == 'POST':
        question_id = request.POST.get('question_id', '')
        question = next((item for item in questions if str(item.pk) == question_id), None)
        if question is None:
            messages.error(request, 'That question is not part of this test.')
            return redirect('assessments:employee_take', attempt_id=attempt.pk)
        selected_id = request.POST.get('selected_option', '')
        selected_option = None
        if selected_id:
            selected_option = next(
                (item for item in question.options.all() if str(item.pk) == selected_id),
                None,
            )
            if selected_option is None:
                messages.error(request, 'Choose an option for the current question.')
                return redirect('assessments:employee_take', attempt_id=attempt.pk)
        if timezone.now() >= attempt.deadline:
            _finalize_attempt(attempt, timed_out=True)
            messages.info(request, 'The test time expired and your saved answers were submitted.')
            return redirect('assessments:employee_result', attempt_id=attempt.pk)

        with transaction.atomic():
            AssessmentAnswer.objects.update_or_create(
                attempt=attempt,
                question=question,
                defaults={'selected_option': selected_option},
            )
            if request.POST.get('save_only') == '1':
                return JsonResponse({'saved': True})
            if request.POST.get('submit_test') == '1':
                _finalize_attempt(attempt)
                messages.success(request, 'Your assessment has been submitted.')
                return redirect('assessments:employee_result', attempt_id=attempt.pk)

        target = request.POST.get('target_question', '')
        try:
            target_number = int(target)
        except (TypeError, ValueError):
            target_number = next((index for index, item in enumerate(questions, start=1) if item.pk == question.pk), 1)
        target_number = min(max(target_number, 1), len(questions))
        return redirect(f'{reverse("assessments:employee_take", args=[attempt.pk])}?q={target_number}')

    try:
        question_number = int(request.GET.get('q', '1'))
    except (TypeError, ValueError):
        question_number = 1
    question_number = min(max(question_number, 1), len(questions))
    current_question = questions[question_number - 1] if questions else None
    answers = {
        answer.question_id: answer.selected_option_id
        for answer in attempt.answers.all()
    }
    return render(request, 'assessments/take_test.html', {
        'attempt': attempt,
        'questions': [
            {'id': question.pk, 'text': question.text, 'position': index}
            for index, question in enumerate(questions, start=1)
        ],
        'question_number': question_number,
        'current_question': {
            'id': current_question.pk,
            'text': current_question.text,
            'options': [
                {'id': option.pk, 'text': option.text}
                for option in current_question.options.all()
            ],
        } if current_question else None,
        'answers': answers,
        'selected_option_id': answers.get(current_question.pk) if current_question else None,
        'deadline_epoch': int(attempt.deadline.timestamp()),
    })


@employee_required
def employee_test_result(request, attempt_id):
    attempt = _owned_attempt(attempt_id, request.user)
    if attempt.status == AssessmentAttempt.Status.IN_PROGRESS:
        if timezone.now() >= attempt.deadline:
            attempt = _finalize_attempt(attempt, timed_out=True)
        else:
            return redirect('assessments:employee_take', attempt_id=attempt.pk)
    return render(request, 'assessments/test_result.html', {
        'attempt': attempt,
        'can_retake': attempt.assessment.allow_retakes
        and attempt.assessment.is_published
        and not attempt.assessment.archived_at,
    })
