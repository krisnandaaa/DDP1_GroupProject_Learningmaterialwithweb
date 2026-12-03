from decimal import Decimal
from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from .models import User, UserProfile


INPUT_CSS = (
    'block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm '
    'text-slate-900 placeholder-slate-400 shadow-sm transition '
    'focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-600/20'
)


class StyledAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(
            attrs={'class': INPUT_CSS, 'placeholder': 'Username', 'autocomplete': 'username'}
        )
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={
                'class': INPUT_CSS,
                'placeholder': '••••••••',
                'autocomplete': 'current-password',
            }
        )
    )


class StudentRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={'class': INPUT_CSS, 'placeholder': 'you@university.ac.id', 'autocomplete': 'email'}
        ),
    )
    first_name = forms.CharField(
        required=True,
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'First name'}),
    )
    last_name = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'Last name'}),
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update(
            {'class': INPUT_CSS, 'placeholder': 'Choose a username', 'autocomplete': 'username'}
        )
        self.fields['password1'].widget.attrs.update(
            {'class': INPUT_CSS, 'placeholder': 'Create a strong password', 'autocomplete': 'new-password'}
        )
        self.fields['password2'].widget.attrs.update(
            {'class': INPUT_CSS, 'placeholder': 'Confirm password', 'autocomplete': 'new-password'}
        )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        # Never accept role escalation from registration form.
        user.role = User.ROLE_STUDENT
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
        return user


class AccountProfileForm(forms.ModelForm):
    first_name = forms.CharField(
        required=True,
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS}),
    )
    last_name = forms.CharField(
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={'class': INPUT_CSS}),
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': INPUT_CSS}),
    )

    class Meta:
        model = UserProfile
        fields = ('university', 'major', 'current_semester', 'target_gpa')
        widgets = {
            'university': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Universitas Indonesia'}),
            'major': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. Computer Science'}),
            'current_semester': forms.TextInput(attrs={'class': INPUT_CSS, 'placeholder': 'e.g. 2025/2026 - Odd'}),
            'target_gpa': forms.NumberInput(
                attrs={'class': INPUT_CSS, 'step': '0.01', 'min': '0', 'max': '4.00', 'placeholder': '3.80'}
            ),
        }

    def __init__(self, *args, user: User, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
        self.fields['first_name'].initial = user.first_name
        self.fields['last_name'].initial = user.last_name
        self.fields['email'].initial = user.email

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('Another account is already using this email address.')
        return email

    def clean_target_gpa(self):
        gpa = self.cleaned_data.get('target_gpa')
        if gpa is not None and (gpa < Decimal('0.00') or gpa > Decimal('4.00')):
            raise forms.ValidationError('Target GPA must be between 0.00 and 4.00.')
        return gpa

    def save(self, commit=True):
        profile = super().save(commit=False)
        self.user.first_name = self.cleaned_data['first_name'].strip()
        self.user.last_name = self.cleaned_data['last_name'].strip()
        self.user.email = self.cleaned_data['email']
        if commit:
            self.user.save(update_fields=['first_name', 'last_name', 'email'])
            profile.save()
        return profile
