from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.db import transaction
from django.shortcuts import redirect, render
from .forms import AccountProfileForm, StudentRegistrationForm, StyledAuthenticationForm
from .models import UserProfile


class UserLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True


class UserLogoutView(LogoutView):
    next_page = 'accounts:login'


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard:index')

    if request.method == 'POST':
        form = StudentRegistrationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = form.save()
                UserProfile.objects.get_or_create(user=user)
            login(request, user)
            messages.success(request, f'Welcome to Academic Hub, {user.display_name}!')
            return redirect('dashboard:index')
    else:
        form = StudentRegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


@login_required
def settings_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = AccountProfileForm(request.POST, instance=profile, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                form.save()
            messages.success(request, 'Your profile and academic settings have been updated.')
            return redirect('accounts:settings')
    else:
        form = AccountProfileForm(instance=profile, user=request.user)

    return render(
        request,
        'accounts/settings.html',
        {
            'form': form,
            'profile': profile,
            'page_title': 'Settings',
        },
    )
