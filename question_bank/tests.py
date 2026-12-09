import shutil
import tempfile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
import pymupdf
from accounts.models import User
from courses.models import Course
from question_bank.models import ExamCollection, PDFExtractionDraft, Question, protected_pdf_storage


def make_test_pdf(text_lines: list[str]) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for line in text_lines:
        page.insert_text((72, y), line)
        y += 18
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


class QuestionBankPermissionsAndPDFTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.orig_location = protected_pdf_storage.location
        protected_pdf_storage.location = self.temp_dir
        protected_pdf_storage.base_location = self.temp_dir

        self.student = User.objects.create_user(
            username='regular_student',
            email='student@ui.ac.id',
            password='Password123!',
            role=User.ROLE_STUDENT,
        )
        self.admin = User.objects.create_user(
            username='admin_user',
            email='admin@ui.ac.id',
            password='Password123!',
            role=User.ROLE_ADMIN,
            is_staff=True,
        )
        self.course = Course.objects.create(
            code='CSGE601012',
            name='Matematika Diskrit 1',
            default_credits=3,
        )

    def tearDown(self):
        protected_pdf_storage.location = self.orig_location
        protected_pdf_storage.base_location = self.orig_location
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_student_cannot_access_admin_pdf_upload_or_management(self):
        self.client.force_login(self.student)
        pdf_bytes = make_test_pdf(['1. How many permutations of ABC exist?'])
        fake_upload = SimpleUploadedFile('uts2025.pdf', pdf_bytes, content_type='application/pdf')

        self.assertEqual(self.client.get(reverse('question_bank:admin_manage')).status_code, 403)
        self.assertEqual(self.client.get(reverse('question_bank:admin_upload_pdf')).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse('question_bank:admin_upload_pdf'),
                {
                    'course': self.course.pk,
                    'exam_type': 'UTS',
                    'year': 2025,
                    'semester': 'ODD',
                    'pdf_file': fake_upload,
                },
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get(reverse('courses:global_manage')).status_code, 403)
        self.assertEqual(ExamCollection.objects.count(), 0)

    def test_admin_pdf_upload_extracts_for_review_and_rejects_invalid_files(self):
        self.client.force_login(self.admin)

        # Reject spoofed .pdf file without PDF signature
        spoofed = SimpleUploadedFile('evil.pdf', b'<html><script>alert(1)</script></html>', content_type='application/pdf')
        resp_bad = self.client.post(
            reverse('question_bank:admin_upload_pdf'),
            {
                'course': self.course.pk,
                'exam_type': 'UTS',
                'year': 2025,
                'semester': 'ODD',
                'pdf_file': spoofed,
            },
        )
        self.assertEqual(resp_bad.status_code, 200)
        self.assertEqual(ExamCollection.objects.count(), 0)

        # Valid PyMuPDF-generated PDF succeeds and stages draft (not auto-published)
        pdf_bytes = make_test_pdf(
            [
                '1. Prove by induction that sum of first n integers is n(n+1)/2.',
                '2. How many ways can 4 students sit in a row?',
            ]
        )
        valid_pdf = SimpleUploadedFile('uts_2025.pdf', pdf_bytes, content_type='application/pdf')
        resp_ok = self.client.post(
            reverse('question_bank:admin_upload_pdf'),
            {
                'course': self.course.pk,
                'exam_type': 'UTS',
                'year': 2025,
                'semester': 'ODD',
                'pdf_file': valid_pdf,
            },
        )
        self.assertEqual(ExamCollection.objects.count(), 1)
        collection = ExamCollection.objects.first()
        self.assertFalse(collection.is_published)
        draft = PDFExtractionDraft.objects.get(collection=collection)
        self.assertEqual(draft.status, PDFExtractionDraft.STATUS_PENDING)
        self.assertEqual(len(draft.extracted_items), 2)
        self.assertRedirects(resp_ok, reverse('question_bank:admin_review_draft', args=[draft.pk]))

        # Confirm and publish via review view
        resp_confirm = self.client.post(
            reverse('question_bank:admin_review_draft', args=[draft.pk]),
            {
                'action': 'confirm',
                'item_count': '2',
                'publish_now': '1',
                'include_0': '1',
                'number_0': '1',
                'type_0': 'ESSAY',
                'difficulty_0': 'MEDIUM',
                'new_topic_0': 'Induction',
                'prompt_0': draft.extracted_items[0]['prompt'],
                'include_1': '1',
                'number_1': '2',
                'type_1': 'SHORT_ANSWER',
                'difficulty_1': 'EASY',
                'new_topic_1': 'Combinatorics',
                'prompt_1': draft.extracted_items[1]['prompt'],
            },
        )
        self.assertRedirects(resp_confirm, reverse('question_bank:admin_collection_detail', args=[collection.pk]))
        collection.refresh_from_db()
        self.assertTrue(collection.is_published)
        self.assertEqual(Question.objects.filter(collection=collection, is_published=True).count(), 2)

    def test_pdf_extractor_requires_question_number_and_ignores_cover_or_toc(self):
        from django.core.exceptions import ValidationError
        from question_bank.services import split_text_into_candidate_questions, validate_and_extract_pdf

        # Cover-only PDF with no question numbers must be rejected
        cover_pdf = make_test_pdf(
            [
                'UNIVERSITAS INDONESIA',
                'Nama: _______________ NPM: _____________',
                'PERNYATAAN KESANGGUPAN MENTAATI TATA TERTIB UJIAN',
                'Petunjuk Pengerjaan: Kerjakan dengan jujur.',
            ]
        )
        uploaded_cover = SimpleUploadedFile('cover_only.pdf', cover_pdf, content_type='application/pdf')
        with self.assertRaises(ValidationError):
            validate_and_extract_pdf(uploaded_cover)

        # Mixed text: cover + TOC + CPMK + real numbered questions -> keeps only real numbered questions
        mixed_text = (
            'Nama: ____________ NPM: ____________\n'
            'PERNYATAAN KESANGGUPAN MENTAATI TATA TERTIB UJIAN\n'
            '1. Ekivalensi . . . . . . . . . . 4\n'
            '2. Mahasiswa dapat menghitung integral tak wajar\n'
            '1. Hitunglah nilai limit dari fungsi f(x) = (x^2 - 1)/(x - 1) saat x -> 1.\n'
            '2. Buktikan dengan induksi matematika bahwa jumlah n bilangan asli pertama adalah n(n+1)/2.\n'
        )
        items = split_text_into_candidate_questions(mixed_text)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['number'], 1)
        self.assertIn('Hitunglah nilai limit', items[0]['prompt'])
        self.assertEqual(items[1]['number'], 2)
        self.assertIn('Buktikan dengan induksi', items[1]['prompt'])

    def test_question_detail_renders_katex_math_markup(self):
        col = ExamCollection.objects.create(course=self.course, exam_type='UTS', year=2025, is_published=True)
        q = Question.objects.create(
            collection=col,
            question_number=1,
            prompt_text='Hitunglah nilai dari $\\frac{1}{2} + x^2$.',
            latex_expression='\\sum_{i=1}^{n} i = \\frac{n(n+1)}{2}',
            is_published=True,
        )
        resp = self.client.get(reverse('question_bank:question_detail', args=[q.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'katex.min.js')
        self.assertContains(resp, 'math-render.js')
        self.assertContains(resp, 'math-render')
        self.assertContains(resp, 'data-latex-block')

    def test_pdf_extractor_splits_embedded_solution_and_handles_superscripts(self):
        from question_bank.services import split_text_into_candidate_questions

        raw = (
            'UTS Kalkulus 1 Gasal 24/25\n'
            'Nama/NPM: ________\n'
            '1. Hitunglah integral berikut.\n'
            'Jawaban:\n'
            'Gunakan substitusi u = x^2.\n'
            '2. Buktikan bahwa n^2 + n selalu genap.\n'
        )
        items = split_text_into_candidate_questions(raw)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]['prompt'], 'Hitunglah integral berikut.')
        self.assertIn('substitusi', items[0]['answer_key'])
        self.assertIn('\\(n^{2}\\)', items[1]['prompt'])

    def test_pdf_extractor_keeps_essay_subquestions_as_essay_not_mcq(self):
        from question_bank.services import split_text_into_candidate_questions

        raw = (
            '1. Diberikan matriks 2 1 0 0 2 1 1 1 1 A\n'
            'a. Tentukan A^-1 dengan menggunakan operasi baris elementer.\n'
            'b. Hitung det(A) dengan informasi obe tersebut.\n'
            'c. Pergunakan jawaban a untuk menyelesaikan SPL Ax = b dengan bT = [3 2 1]. Halaman 6 dari 8 halaman\n'
        )
        items = split_text_into_candidate_questions(raw)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['question_type'], 'ESSAY')
        self.assertEqual(items[0]['options'], [])
        self.assertIn('a. Tentukan', items[0]['prompt'])
        self.assertNotIn('Halaman 6 dari 8', items[0]['prompt'])

    def test_validate_and_extract_pdf_falls_back_to_pypdf_when_pymupdf_missing(self):
        import builtins
        import sys
        from types import ModuleType, SimpleNamespace
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from question_bank.services import validate_and_extract_pdf

        fake_reader_page = SimpleNamespace(
            extract_text=lambda: '1\n1. Hitung determinan matriks identitas 3x3.\nHal. 1 dari 1'
        )
        fake_pypdf = ModuleType('pypdf')
        fake_pypdf.PdfReader = lambda _stream: SimpleNamespace(pages=[fake_reader_page])

        real_import = builtins.__import__

        def _fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == 'pymupdf':
                raise ImportError('pymupdf omitted in slim serverless build')
            return real_import(name, globals, locals, fromlist, level)

        uploaded = SimpleUploadedFile('sample.pdf', b'%PDF-1.4\n%fake-body', content_type='application/pdf')
        with patch.dict(sys.modules, {'pypdf': fake_pypdf}):
            with patch('builtins.__import__', side_effect=_fake_import):
                result = validate_and_extract_pdf(uploaded)

        self.assertEqual(result.page_count, 1)
        self.assertEqual(len(result.questions), 1)
        self.assertIn('determinan matriks identitas', result.questions[0]['prompt'])
        self.assertNotIn('Hal. 1 dari 1', result.questions[0]['prompt'])

    def test_pacil_question_bank_seed_json_is_valid_and_loadable(self):
        import json
        from question_bank.seed_service import SEED_FILE

        self.assertTrue(SEED_FILE.exists())
        payload = json.loads(SEED_FILE.read_text(encoding='utf-8'))
        self.assertGreater(len(payload.get('courses', [])), 0)
        self.assertGreater(len(payload.get('collections', [])), 0)
