from django import forms
from jobs.models import Job

from .models import AssessmentTest


class AssessmentTestForm(forms.ModelForm):
    job = forms.ModelChoiceField(queryset=Job.objects.none())

    class Meta:
        model = AssessmentTest
        fields = [
            'job',
            'title',
            'description',
            'duration_minutes',
            'total_marks',
            'pass_marks',
            'instructions',
            'is_published',
            'allow_retakes',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'instructions': forms.Textarea(attrs={'rows': 4}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['job'].queryset = Job.objects.filter(recruiter=user).select_related('company')
        self.fields['duration_minutes'].min_value = 1
        self.fields['total_marks'].min_value = 1
        self.fields['pass_marks'].min_value = 0
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')
        self.fields['is_published'].widget.attrs['class'] = 'form-check-input'
        self.fields['allow_retakes'].widget.attrs['class'] = 'form-check-input'

    def clean(self):
        cleaned = super().clean()
        total_marks = cleaned.get('total_marks')
        pass_marks = cleaned.get('pass_marks')
        if total_marks is not None and pass_marks is not None and pass_marks > total_marks:
            self.add_error('pass_marks', 'Pass marks cannot exceed total marks.')
        return cleaned


class AssessmentQuestionForm(forms.Form):
    CORRECT_CHOICES = [(str(number), f'Option {number}') for number in range(1, 7)]

    text = forms.CharField(widget=forms.Textarea(attrs={'rows': 2}))
    marks = forms.IntegerField(min_value=1)
    option_1 = forms.CharField(max_length=500, required=False, label='Option 1')
    option_2 = forms.CharField(max_length=500, required=False, label='Option 2')
    option_3 = forms.CharField(max_length=500, required=False, label='Option 3')
    option_4 = forms.CharField(max_length=500, required=False, label='Option 4')
    option_5 = forms.CharField(max_length=500, required=False, label='Option 5')
    option_6 = forms.CharField(max_length=500, required=False, label='Option 6')
    correct_option = forms.ChoiceField(choices=CORRECT_CHOICES, widget=forms.RadioSelect)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')
        self.fields['correct_option'].widget.attrs['class'] = 'form-check-input'

    def clean(self):
        cleaned = super().clean()
        text = cleaned.get('text')
        if not text:
            return cleaned
        options = [cleaned.get(f'option_{number}', '').strip() for number in range(1, 7)]
        populated = [option for option in options if option]
        if len(populated) < 2:
            raise forms.ValidationError('Each question needs at least two non-empty options.')
        if len(set(populated)) != len(populated):
            raise forms.ValidationError('Options for a question must be distinct.')
        correct_option = cleaned.get('correct_option')
        if correct_option and not options[int(correct_option) - 1]:
            self.add_error('correct_option', 'Choose one of the options that has text.')
        return cleaned


