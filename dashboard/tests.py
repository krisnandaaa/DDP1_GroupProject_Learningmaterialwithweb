from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from courses.models import Course, UserCourse
from grade_tracker.models import AssessmentComponent
from grade_tracker.services import ensure_grade_course


class DashboardAndCoursesTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username='dash_student', email='dash@ui.ac.id', password='Password123!'
        )
        self.other = User.objects.create_user(
            username='other_student', email='other@ui.ac.id', password='Password123!'
        )
        self.global_course = Course.objects.create(
            code='CSCM601234', name='Algorithms & Data Structures', default_credits=4
        )

    def test_empty_dashboard_renders_clean_empty_state(self):
        self.client.force_login(self.student)
        resp = self.client.get(reverse('dashboard:index'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Your academic workspace is ready')

    def test_dashboard_with_one_course_and_htmx_what_if(self):
        self.client.force_login(self.student)
        uc = UserCourse.objects.create(
            user=self.student,
            global_course=self.global_course,
            code=self.global_course.code,
            name=self.global_course.name,
            credits=4,
        )
        gc = ensure_grade_course(uc)
        AssessmentComponent.objects.create(
            grade_course=gc, name='UTS', weight=Decimal('50'), score=Decimal('80')
        )
        uas = AssessmentComponent.objects.create(
            grade_course=gc, name='UAS', weight=Decimal('50'), score=None
        )

        resp = self.client.get(reverse('dashboard:index'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'CSCM601234')
        self.assertContains(resp, 'Upcoming Academic Targets')

        # What-if simulator endpoint via HTMX
        sim_resp = self.client.post(
            reverse('grade_tracker:what_if', args=[uc.pk]),
            {f'sim_{uas.pk}': '92'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(sim_resp.status_code, 200)
        self.assertContains(sim_resp, '86.00')

    def test_user_course_idor_protection(self):
        uc = UserCourse.objects.create(
            user=self.student, code='PRIV101', name='Private Course', credits=3
        )
        self.client.force_login(self.other)
        self.assertEqual(
            self.client.get(reverse('courses:user_course_update', args=[uc.pk])).status_code, 404
        )
        self.assertEqual(
            self.client.post(reverse('courses:user_course_delete', args=[uc.pk])).status_code, 404
        )
        self.assertTrue(UserCourse.objects.filter(pk=uc.pk).exists())

    def test_database_url_parser_supports_postgresql(self):
        from config.settings import _database_from_url

        cfg = _database_from_url('postgres://studyeasy:s3cr3t@db.example.com:5432/studyeasy_db?sslmode=require')
        self.assertEqual(cfg['ENGINE'], 'django.db.backends.postgresql')
        self.assertEqual(cfg['NAME'], 'studyeasy_db')
        self.assertEqual(cfg['USER'], 'studyeasy')
        self.assertEqual(cfg['PASSWORD'], 's3cr3t')
        self.assertEqual(cfg['HOST'], 'db.example.com')
        self.assertEqual(cfg['PORT'], '5432')
        self.assertEqual(cfg['OPTIONS'], {'sslmode': 'require'})

    def test_vercel_path_restore_middleware_handles_rewritten_paths(self):
        from io import BytesIO
        from api.index import _VercelPathRestoreMiddleware

        captured = {}

        def dummy_wsgi(environ, start_response):
            captured['PATH_INFO'] = environ['PATH_INFO']
            captured['QUERY_STRING'] = environ['QUERY_STRING']
            start_response('200 OK', [('Content-Type', 'text/plain')])
            return [b'ok']

        mw = _VercelPathRestoreMiddleware(dummy_wsgi)

        statuses = []
        body = b''.join(
            mw(
                {
                    'PATH_INFO': '/api/index.py',
                    'QUERY_STRING': '__vercel_path=/question-bank/&page=2',
                    'wsgi.input': BytesIO(),
                },
                lambda status, headers: statuses.append(status),
            )
        )
        self.assertEqual(body, b'ok')
        self.assertEqual(captured['PATH_INFO'], '/question-bank/')
        self.assertEqual(captured['QUERY_STRING'], 'page=2')

        mw(
            {'PATH_INFO': '/api/index.py', 'QUERY_STRING': '__vercel_path=/', 'wsgi.input': BytesIO()},
            lambda status, headers: None,
        )
        self.assertEqual(captured['PATH_INFO'], '/')
        self.assertEqual(captured['QUERY_STRING'], '')

    def test_vercel_asgi_path_restore_middleware_handles_http_scope(self):
        import asyncio
        from config.asgi import _VercelASGIPathRestoreMiddleware

        captured = {}

        async def dummy_asgi(scope, receive, send):
            captured['path'] = scope['path']
            captured['query_string'] = scope['query_string']

        mw = _VercelASGIPathRestoreMiddleware(dummy_asgi)
        asyncio.run(
            mw(
                {
                    'type': 'http',
                    'path': '/api/index.py',
                    'query_string': b'__vercel_path=/accounts/login/&next=/',
                },
                None,
                None,
            )
        )
        self.assertEqual(captured['path'], '/accounts/login/')
        self.assertEqual(captured['query_string'], b'next=%2F')
