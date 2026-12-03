from django import forms
from accounts.forms import INPUT_CSS
from .models import Course, UserCourse


class GlobalCourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ('code', 'name', 'department', 'default_credits', 'description', 'is_active')
        widgets = {
            'code': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. CSGE601012'}),
            'name': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Matematika Diskrit 1'}),
            'department': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Computer Science'}),
            'default_credits': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 1, 'max': 12}),
            'description': forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 3, 'placeholder': 'Course syllabus summary...'}),
            'is_active': forms.CheckboxInput(
                attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
            ),
        }

    def clean_code(self):
        return self.cleaned_data['code'].strip().upper()


class UserCourseForm(forms.ModelForm):
    global_course = forms.ModelChoiceField(
        queryset=Course.objects.filter(is_active=True),
        required=False,
        empty_label='Custom course (enter manually)',
        widget=forms.Select(attrs={'class': INPUT_CSS}),
        help_text='Optionally link a global catalog course to prefill details and connect to its Question Bank.',
    )

    class Meta:
        model = UserCourse
        fields = (
            'global_course',
            'code',
            'name',
            'credits',
            'semester',
            'semester_order',
            'is_active',
            'notes',
        )
        widgets = {
            'code': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. CSGE601012'}),
            'name': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Matematika Diskrit 1'}),
            'credits': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 0, 'max': 12}),
            'semester': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. 2025/2026 - Odd'}),
            'semester_order': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 1, 'max': 20}),
            'is_active': forms.CheckboxInput(
                attrs={'class': 'h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600'}
            ),
            'notes': forms.Textarea(attrs={'class': INPUT_CSS, 'rows': 2, 'placeholder': 'Optional study notes...'}),
        }

    def clean_code(self):
        return self.cleaned_data['code'].strip().upper()
