from django.test import TestCase
from django.urls import reverse
from accounts.models import User


class AuthenticationAndRoleTests(TestCase):
    def test_guest_user_can_browse_public_pages_without_login(self):
        guest_urls = [
            reverse('dashboard:index'),
            reverse('courses:my_courses'),
            reverse('grade_tracker:index'),
            reverse('question_bank:index'),
            reverse('practice:generator'),
            reverse('practice:history'),
            reverse('competitions:index'),
        ]
        for url in guest_urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Expected 200 for {url}')
            self.assertContains(resp, 'studieasy')
            self.assertContains(resp, 'Admin Login')

    def test_guest_session_can_create_and_isolate_course(self):
        resp = self.client.post(
            reverse('courses:user_course_create'),
            {
                'code': 'CS101',
                'name': 'Intro to Programming',
                'credits': 3,
                'semester': '2025/2026 - Odd',
                'semester_order': 1,
                'is_active': 'on',
            },
        )
        self.assertRedirects(resp, reverse('courses:my_courses'))
        dash_resp = self.client.get(reverse('dashboard:index'))
        self.assertContains(dash_resp, 'CS101')

        # Another anonymous browser session must not see the first guest's course
        other_client = self.client_class()
        other_dash = other_client.get(reverse('dashboard:index'))
        self.assertNotContains(other_dash, 'CS101')

    def test_login_page_offers_admin_login_and_guest_option(self):
        resp = self.client.get(reverse('accounts:login'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'studieasy')
        self.assertContains(resp, 'Sign in as Admin')
        self.assertContains(resp, 'Continue as Guest')

    def test_admin_routes_require_login_for_guests(self):
        admin_urls = [
            reverse('courses:global_manage'),
            reverse('question_bank:admin_manage'),
            reverse('accounts:settings'),
        ]
        for url in admin_urls:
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

    def test_ensure_admin_from_env_creates_and_skips_when_unset(self):
        import os
        from unittest.mock import patch
        from accounts.bootstrap import ensure_admin_from_env

        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(ensure_admin_from_env())

        with patch.dict(
            os.environ,
            {
                'DJANGO_ADMIN_USERNAME': 'vercel_admin',
                'DJANGO_ADMIN_EMAIL': 'admin@studyeasy.id',
                'DJANGO_ADMIN_PASSWORD': 'StrongPassword123!',
            },
            clear=False,
        ):
            self.assertTrue(ensure_admin_from_env())
            admin_user = User.objects.get(username='vercel_admin')
            self.assertEqual(admin_user.role, User.ROLE_ADMIN)
            self.assertTrue(admin_user.is_staff)
            self.assertTrue(admin_user.is_superuser)
            self.assertTrue(admin_user.is_administrator)
            self.assertTrue(admin_user.check_password('StrongPassword123!'))
