from decimal import Decimal
from django import forms
from accounts.forms import INPUT_CSS
from .models import AssessmentComponent, GradeCourse


class TargetScoreForm(forms.ModelForm):
    class Meta:
        model = GradeCourse
        fields = ('target_score',)
        widgets = {
            'target_score': forms.NumberInput(
                attrs={
                    'class': INPUT_CSS,
                    'step': '0.01',
                    'min': '0',
                    'max': '100',
                    'placeholder': '85.00',
                }
            )
        }


class AssessmentComponentForm(forms.ModelForm):
    class Meta:
        model = AssessmentComponent
        fields = ('name', 'weight', 'score')
        widgets = {
            'name': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'e.g. UTS, UAS, Quiz, Assignments'}
            ),
            'weight': forms.NumberInput(
                attrs={'class': INPUT_CSS, 'step': '0.01', 'min': '0', 'max': '100', 'placeholder': '30'}
            ),
            'score': forms.NumberInput(
                attrs={
                    'class': INPUT_CSS,
                    'step': '0.01',
                    'min': '0',
                    'max': '100',
                    'placeholder': 'Leave blank if ungraded',
                }
            ),
        }

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if not name:
            raise forms.ValidationError('Assessment name is required.')
        return name

    def clean_weight(self):
        weight = self.cleaned_data['weight']
        if weight < Decimal('0.00') or weight > Decimal('100.00'):
            raise forms.ValidationError('Weight must be between 0 and 100%.')
        return weight

    def clean_score(self):
        score = self.cleaned_data.get('score')
        if score is not None and (score < Decimal('0.00') or score > Decimal('100.00')):
            raise forms.ValidationError('Score must be between 0 and 100.')
        return score
