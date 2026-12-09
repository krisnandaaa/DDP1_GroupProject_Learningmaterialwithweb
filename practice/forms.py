from django import forms
from accounts.forms import INPUT_CSS
from courses.models import Course
from question_bank.models import ExamCollection, Question, Topic


class PracticeGeneratorForm(forms.Form):
    course = forms.ModelChoiceField(
        queryset=Course.objects.filter(is_active=True).order_by('code'),
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    title = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'Optional (e.g. Combinatorics Drill)'}),
    )
    exam_types = forms.MultipleChoiceField(
        required=False,
        choices=ExamCollection.EXAM_TYPE_CHOICES,
        widget=forms.CheckboxSelectMultiple(
            attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
        ),
    )
    year = forms.IntegerField(
        required=False,
        min_value=1990,
        max_value=2100,
        widget=forms.NumberInput(attrs={'class': INPUT_CSS, 'placeholder': 'All years'}),
    )
    topic = forms.ModelChoiceField(
        queryset=Topic.objects.none(),
        required=False,
        empty_label='All topics',
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    difficulty = forms.ChoiceField(
        required=False,
        choices=[('', 'Any difficulty')] + list(Question.DIFFICULTY_CHOICES),
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    question_type = forms.ChoiceField(
        required=False,
        choices=[('', 'Any question type')] + list(Question.QUESTION_TYPE_CHOICES),
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    question_count = forms.IntegerField(
        min_value=1,
        max_value=100,
        initial=10,
        widget=forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 1, 'max': 100}),
    )

    def __init__(self, *args, course_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        selected_course_id = course_id
        if self.is_bound:
            selected_course_id = self.data.get('course') or selected_course_id
        elif self.initial.get('course'):
            c = self.initial.get('course')
            selected_course_id = c.pk if hasattr(c, 'pk') else c

        if selected_course_id and str(selected_course_id).isdigit():
            self.fields['topic'].queryset = Topic.objects.filter(course_id=int(selected_course_id)).order_by('name')
        else:
            self.fields['topic'].queryset = Topic.objects.all().order_by('course__code', 'name')
