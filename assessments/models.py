from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from applications.models import JobApplication
from jobs.models import Job


class AssessmentTest(models.Model):
    job = models.ForeignKey(Job, on_delete=models.PROTECT, related_name='assessment_tests')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_assessment_tests',
    )
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    duration_minutes = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    total_marks = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    pass_marks = models.PositiveIntegerField()
    instructions = models.TextField(blank=True)
    is_published = models.BooleanField(default=False)
    allow_retakes = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['job', 'is_published', 'archived_at']),
        ]

    def clean(self):
        if self.duration_minutes is not None and self.duration_minutes < 1:
            raise ValidationError({'duration_minutes': 'Duration must be at least one minute.'})
        if self.total_marks is not None and self.total_marks < 1:
            raise ValidationError({'total_marks': 'Total marks must be at least one.'})
        if self.pass_marks is not None and self.total_marks is not None and self.pass_marks > self.total_marks:
            raise ValidationError({'pass_marks': 'Pass marks cannot exceed total marks.'})

    def __str__(self):
        return f'{self.title} - {self.job.title}'


class AssessmentQuestion(models.Model):
    assessment = models.ForeignKey(AssessmentTest, on_delete=models.CASCADE, related_name='questions')
    position = models.PositiveSmallIntegerField()
    text = models.TextField()
    marks = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ['position', 'pk']
        constraints = [
            models.UniqueConstraint(fields=['assessment', 'position'], name='unique_assessment_question_position'),
        ]

    def __str__(self):
        return f'Question {self.position} for {self.assessment}'


class AssessmentOption(models.Model):
    question = models.ForeignKey(AssessmentQuestion, on_delete=models.CASCADE, related_name='options')
    position = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ['position', 'pk']
        constraints = [
            models.UniqueConstraint(fields=['question', 'position'], name='unique_assessment_option_position'),
        ]

    def __str__(self):
        return self.text


class AssessmentAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress', 'In progress'
        SUBMITTED = 'submitted', 'Submitted'
        TIMED_OUT = 'timed_out', 'Timed out'

    assessment = models.ForeignKey(AssessmentTest, on_delete=models.PROTECT, related_name='attempts')
    application = models.ForeignKey(JobApplication, on_delete=models.CASCADE, related_name='assessment_attempts')
    attempt_number = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField(default=timezone.now)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.PositiveIntegerField(null=True, blank=True)
    passed = models.BooleanField(null=True, blank=True)

    class Meta:
        ordering = ['-attempt_number', '-started_at']
        constraints = [
            models.UniqueConstraint(
                fields=['assessment', 'application', 'attempt_number'],
                name='unique_assessment_application_attempt_number',
            ),
        ]
        indexes = [
            models.Index(fields=['assessment', 'status', 'submitted_at']),
            models.Index(fields=['application', 'assessment']),
        ]

    @property
    def percentage(self):
        if self.score is None or not self.assessment.total_marks:
            return None
        return round(self.score * 100 / self.assessment.total_marks, 1)

    @property
    def completion_seconds(self):
        if not self.submitted_at:
            return None
        return max(0, int((self.submitted_at - self.started_at).total_seconds()))

    @property
    def deadline(self):
        from datetime import timedelta

        return self.started_at + timedelta(minutes=self.assessment.duration_minutes)

    def __str__(self):
        return f'{self.application} - {self.assessment} (attempt {self.attempt_number})'


class AssessmentAnswer(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(AssessmentQuestion, on_delete=models.PROTECT, related_name='answers')
    selected_option = models.ForeignKey(
        AssessmentOption,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='selected_answers',
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='unique_answer_per_attempt_question'),
        ]

    def clean(self):
        if self.attempt_id and self.question_id and self.attempt.assessment_id != self.question.assessment_id:
            raise ValidationError('The selected question does not belong to this assessment.')
        if self.selected_option_id and self.selected_option.question_id != self.question_id:
            raise ValidationError('The selected option does not belong to this question.')
