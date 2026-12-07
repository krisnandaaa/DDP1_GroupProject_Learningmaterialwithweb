from django import forms
from accounts.forms import INPUT_CSS
from courses.models import Course
from .models import ExamCollection, Question, Topic


class ExamPDFUploadForm(forms.Form):
    course = forms.ModelChoiceField(
        queryset=Course.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    exam_type = forms.ChoiceField(
        choices=ExamCollection.EXAM_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    year = forms.IntegerField(
        min_value=1990,
        max_value=2100,
        initial=2025,
        widget=forms.NumberInput(attrs={'class': INPUT_CSS}),
    )
    semester = forms.ChoiceField(
        choices=ExamCollection.SEMESTER_CHOICES,
        widget=forms.Select(attrs={'class': INPUT_CSS}),
    )
    title = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'Optional (auto-generated if blank)'}),
    )
    pdf_file = forms.FileField(
        widget=forms.ClearableFileInput(
            attrs={
                'class': 'block w-full text-sm text-slate-600 file:mr-4 file:rounded-lg file:border-0 file:bg-brand-50 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-brand-700 hover:file:bg-brand-100',
                'accept': '.pdf,application/pdf',
            }
        )
    )


class ExamCollectionForm(forms.ModelForm):
    class Meta:
        model = ExamCollection
        fields = ('course', 'exam_type', 'year', 'semester', 'title', 'source_url', 'is_published')
        widgets = {
            'course': forms.Select(attrs={'class': INPUT_CSS}),
            'exam_type': forms.Select(attrs={'class': INPUT_CSS}),
            'year': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 1990, 'max': 2100}),
            'semester': forms.Select(attrs={'class': INPUT_CSS}),
            'title': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. UTS 2025'}),
            'source_url': forms.URLInput(attrs={'class': INPUT_CSS, 'placeholder': 'https://drive.google.com/... (optional)'}),
            'is_published': forms.CheckboxInput(
                attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
            ),
        }


class QuestionForm(forms.ModelForm):
    new_topic_name = forms.CharField(
        required=False,
        max_length=120,
        widget=forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'Or type a new topic name'}),
    )
    image_upload = forms.ImageField(
        required=False,
        widget=forms.ClearableFileInput(
            attrs={'class': 'block w-full text-xs text-slate-600', 'accept': 'image/*'}
        ),
    )

    class Meta:
        model = Question
        fields = (
            'question_number',
            'topic',
            'difficulty',
            'question_type',
            'prompt_text',
            'latex_expression',
            'answer_key',
            'explanation',
            'hide_answer_key',
            'is_published',
        )
        widgets = {
            'question_number': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 1}),
            'topic': forms.Select(attrs={'class': INPUT_CSS}),
            'difficulty': forms.Select(attrs={'class': INPUT_CSS}),
            'question_type': forms.Select(attrs={'class': INPUT_CSS}),
            'prompt_text': forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 4}),
            'latex_expression': forms.Textarea(
                attrs={'class': INPUT_CSS, 'rows': 2, 'placeholder': 'Optional LaTeX expression e.g. \\sum_{i=1}^n i = \\frac{n(n+1)}{2}'}
            ),
            'answer_key': forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 2}),
            'explanation': forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 2}),
            'hide_answer_key': forms.CheckboxInput(
                attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
            ),
            'is_published': forms.CheckboxInput(
                attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
            ),
        }

    def __init__(self, *args, course: Course, **kwargs):
        self.course = course
        super().__init__(*args, **kwargs)
        self.fields['topic'].queryset = Topic.objects.filter(course=course).order_by('name')
        self.fields['topic'].required = False

    def save(self, commit=True):
        question = super().save(commit=False)
        new_topic = self.cleaned_data.get('new_topic_name', '').strip()
        if new_topic:
            topic_obj, _ = Topic.objects.get_or_create(course=self.course, name=new_topic)
            question.topic = topic_obj
        if commit:
            question.save()
        return question
