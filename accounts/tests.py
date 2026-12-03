from django.test import TestCase
from django.urls import reverse
from accounts.models import User


class AuthenticationAndRoleTests(TestCase):
    def test_anonymous_user_redirected_to_login(self):
        protected_urls = [
            reverse('dashboard:index'),
            reverse('courses:my_courses'),
            reverse('grade_tracker:index'),
            reverse('question_bank:index'),
            reverse('practice:generator'),
            reverse('practice:history'),
            reverse('accounts:settings'),
        ]
        for url in protected_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302)
            self.assertIn('/accounts/login/', resp['Location'])

    def test_registration_assigns_student_role_and_ignores_escalation(self):
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'username': 'alice_student',
                'email': 'alice@ui.ac.id',
                'first_name': 'Alice',
                'last_name': 'Student',
                'password1': 'Str0ngPass!2025',
                'password2': 'Str0ngPass!2025',
                'role': 'admin',  # forged field must be ignored
                'is_staff': 'true',
                'is_superuser': 'true',
            },
        )
        self.assertRedirects(resp, reverse('dashboard:index'))
        user = User.objects.get(username='alice_student')
        self.assertEqual(user.role, User.ROLE_STUDENT)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertFalse(user.is_administrator)
        self.assertTrue(hasattr(user, 'profile'))
