from dataclasses import dataclass
from pathlib import Path
import re
from django.conf import settings
from django.core.exceptions import ValidationError
from .question_quality import clean_question_text, is_non_question_text


# Strict question-number starter:
# Matches "1. ...", "1) ...", "No. 1 ...", "Soal 1 ...", "Question 1 ...", "[1] ..."
# Excludes decimals like "4.00" via (?!\d) and years/huge numbers by limiting to 1-2 digits (1..60).
QUESTION_START_RE = re.compile(
    r'^(?:'
    r'(?:No\.?|Nomor|Soal|Question)\s*(\d{1,2})\s*[.):]?\s*(.*)'
    r'|'
    r'\[(\d{1,2})\]\s*(.*)'
    r'|'
    r'(\d{1,2})\s*[.)](?!\d)\s*(.*)'
    r')$',
    re.IGNORECASE,
)
MCQ_OPTION_RE = re.compile(r'^([A-Ea-e])[.)]\s+(.+)$')


@dataclass
class ExtractedPDFResult:
    raw_text: str
    page_count: int
    questions: list[dict]
    raw_bytes: bytes


def validate_and_extract_pdf(uploaded_file) -> ExtractedPDFResult:
    """
    Strictly validate an uploaded PDF file (extension, size, magic header, PyMuPDF structure)
    and extract candidate exam questions for administrator review.
    """
    if uploaded_file is None:
        raise ValidationError('Please select a PDF file to upload.')

    suffix = Path(uploaded_file.name or '').suffix.lower()
    if suffix != '.pdf':
        raise ValidationError('Invalid file extension. Only .pdf files are permitted.')

    max_bytes = getattr(settings, 'MAX_PDF_UPLOAD_BYTES', 15 * 1024 * 1024)
    if uploaded_file.size <= 0:
        raise ValidationError('The uploaded PDF file is empty.')
    if uploaded_file.size > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise ValidationError(f'PDF file exceeds maximum allowed size of {max_mb} MB.')

    uploaded_file.seek(0)
    raw_bytes = uploaded_file.read()
    uploaded_file.seek(0)

    if len(raw_bytes) > max_bytes:
        raise ValidationError('Uploaded PDF exceeds the maximum allowed byte size.')

    if not raw_bytes.lstrip().startswith(b'%PDF-'):
        raise ValidationError('File content does not match a valid PDF signature (%PDF-).')

    try:
        import pymupdf
    except ImportError as exc:
        raise ValidationError('PyMuPDF is required for PDF extraction. Install it via pip install pymupdf.') from exc

    try:
        doc = pymupdf.open(stream=raw_bytes, filetype='pdf')
    except Exception as exc:
        raise ValidationError('Could not parse PDF file. Ensure it is a valid, uncorrupted PDF.') from exc

    try:
        page_count = doc.page_count
        if page_count == 0:
            raise ValidationError('The uploaded PDF contains zero pages.')

        pages_text = []
        for idx in range(page_count):
            page = doc.load_page(idx)
            text = page.get_text('text') or ''
            if text.strip():
                pages_text.append(text.strip())
    finally:
        doc.close()

    full_text = '\n\n'.join(pages_text).strip()
    if not full_text:
        raise ValidationError(
            'No selectable text was found in this PDF (it may be a scanned image PDF). '
            'You can still create questions manually.'
        )

    parsed_questions = split_text_into_candidate_questions(full_text)
    if not parsed_questions:
        raise ValidationError(
            'No numbered questions were detected in this PDF. Each question must start with a '
            'question number (e.g. "1.", "No. 1", or "Soal 1"); cover pages and instructions are ignored.'
        )

    return ExtractedPDFResult(
        raw_text=full_text,
        page_count=page_count,
        questions=parsed_questions,
        raw_bytes=raw_bytes,
    )


def _match_question_start(line: str) -> tuple[int, str] | None:
    match = QUESTION_START_RE.match(line)
    if not match:
        return None
    if match.group(1) is not None:
        num, body = int(match.group(1)), match.group(2)
    elif match.group(3) is not None:
        num, body = int(match.group(3)), match.group(4)
    else:
        num, body = int(match.group(5)), match.group(6)

    if num < 1 or num > 60:
        return None
    return num, (body or '').strip()


def split_text_into_candidate_questions(raw_text: str) -> list[dict]:
    """
    Parse numbered exam text into editable draft question dicts.
    Strictly requires each question block to begin with an explicit question number;
    unnumbered cover pages, exam instructions, and non-question fragments are discarded.
    """
    lines = [line.rstrip() for line in raw_text.splitlines()]
    items: list[dict] = []
    current: dict | None = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current and current['prompt']:
                current['prompt'] += '\n'
            continue

        q_start = _match_question_start(stripped)
        if q_start is not None:
            if current is not None:
                _finalize_and_append(current, items)
            q_num, q_body = q_start
            current = {
                'number': q_num,
                'prompt': q_body,
                'options': [],
                'question_type': 'ESSAY',
                'difficulty': 'MEDIUM',
                'answer_key': '',
                'latex_expression': '',
            }
            continue

        # Anything before the first numbered question is cover/header/instruction -> ignore.
        if current is not None:
            opt_match = MCQ_OPTION_RE.match(stripped)
            if opt_match:
                current['options'].append(
                    {'label': opt_match.group(1).upper(), 'text': clean_question_text(opt_match.group(2))}
                )
            else:
                if current['options']:
                    current['options'][-1]['text'] = clean_question_text(
                        current['options'][-1]['text'] + ' ' + stripped
                    )
                else:
                    if current['prompt'] and not current['prompt'].endswith('\n'):
                        current['prompt'] += '\n'
                    current['prompt'] += stripped

    if current is not None:
        _finalize_and_append(current, items)

    return items


def _finalize_and_append(item: dict, items: list[dict]) -> None:
    item['prompt'] = clean_question_text(item['prompt'])
    if is_non_question_text(item['prompt']):
        return
    if len(item['options']) >= 2:
        item['question_type'] = 'MCQ'
    items.append(item)
