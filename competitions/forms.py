from django import forms
from accounts.forms import INPUT_CSS
from .models import Competition, TeamMembership, TeamRoom


class CompetitionForm(forms.ModelForm):
    class Meta:
        model = Competition
        fields = (
            'title',
            'category',
            'organizer',
            'registration_deadline',
            'event_date',
            'external_url',
            'description',
        )
        widgets = {
            'title': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'e.g. GEMASTIK XVIII - Software Development'}
            ),
            'category': forms.Select(attrs={'class': INPUT_CSS}),
            'organizer': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Kemendikbud / BEM Fasilkom UI'}
            ),
            'registration_deadline': forms.DateInput(attrs={'class': INPUT_CSS, 'type': 'date'}),
            'event_date': forms.DateInput(attrs={'class': INPUT_CSS, 'type': 'date'}),
            'external_url': forms.URLInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'https://... (optional)'}
            ),
            'description': forms.Textarea(
                attrs={
                    'class': INPUT_CSS,
                    'rows': 3,
                    'placeholder': 'Competition overview, theme, prizes, or eligibility...',
                }
            ),
        }


class TeamRoomForm(forms.ModelForm):
    def __init__(self, *args, include_competition: bool = True, **kwargs):
        super().__init__(*args, **kwargs)
        if not include_competition:
            self.fields.pop('competition', None)
        else:
            self.fields['competition'].queryset = Competition.objects.all().order_by('-created_at')
            self.fields['competition'].empty_label = 'Select a posted competition...'

    class Meta:
        model = TeamRoom
        fields = (
            'competition',
            'title',
            'looking_for_roles',
            'max_members',
            'contact_info',
            'description',
        )
        widgets = {
            'competition': forms.Select(attrs={'class': INPUT_CSS}),
            'title': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Tim Fasilkom - Cari Backend & UI/UX'}
            ),
            'looking_for_roles': forms.TextInput(
                attrs={
                    'class': INPUT_CSS,
                    'placeholder': 'e.g. Backend Dev (Django), UI/UX Designer / Roamer / Pitcher',
                }
            ),
            'max_members': forms.NumberInput(attrs={'class': INPUT_CSS, 'min': 2, 'max': 20}),
            'contact_info': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Discord: @username / WA: 0812...'}
            ),
            'description': forms.Textarea(
                attrs={
                    'class': INPUT_CSS,
                    'rows': 4,
                    'placeholder': 'Describe who you are looking for, expected skills, target achievement, and practice schedule...',
                }
            ),
        }

    def clean_max_members(self):
        max_members = self.cleaned_data['max_members']
        if self.instance and self.instance.pk:
            accepted = self.instance.memberships.filter(status=TeamMembership.STATUS_ACCEPTED).count()
            if max_members < accepted:
                raise forms.ValidationError(
                    f'Team size cannot be less than current accepted members ({accepted}).'
                )
        return max_members


class TeamJoinForm(forms.ModelForm):
    class Meta:
        model = TeamMembership
        fields = ('role_applied', 'message')
        widgets = {
            'role_applied': forms.TextInput(
                attrs={'class': INPUT_CSS, 'placeholder': 'Role you want to fill, e.g. Backend Dev / Jungler'}
            ),
            'message': forms.Textarea(
                attrs={
                    'class': INPUT_CSS,
                    'rows': 3,
                    'placeholder': 'Introduce yourself, relevant skills/experience, and availability...',
                }
            ),
        }
