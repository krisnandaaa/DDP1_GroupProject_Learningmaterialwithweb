from dataclasses import dataclass
from pathlib import Path
import re
from statistics import median
from django.conf import settings
from django.core.exceptions import ValidationError
from .question_quality import (
    clean_question_text,
    format_math_expressions,
    has_corrupted_options,
    is_essay_subquestions_not_mcq,
    is_non_question_text,
    normalize_math_unicode,
    split_embedded_solution,
)


# Strict question-number starter:
# Matches "1. ...", "1) ...", "No. 1 ...", "Soal 1 ...", "Question 1 ...", "[1] ..."
# Excludes decimals like "4.00" via (?!\d) and huge numbers by limiting to 1..60.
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
_PAGE_EDGE_BOILERPLATE_RE = re.compile(
    r'^(?:\d{1,3}|Hal\.?\s*\d+\s+dari\s+\d+|Page\s+\d+\s+of\s+\d+|'
    r'.*(?:Nama/NPM|FASILKOM\s+UI|Attempt\s+review\s+\d+/\d+).*)$',
    re.IGNORECASE,
)


@dataclass
class ExtractedPDFResult:
    raw_text: str
    page_count: int
    questions: list[dict]
    raw_bytes: bytes


def _extract_page_lines_structured(page) -> list[str]:
    """
    Extract text lines using PyMuPDF span geometry so superscripts/subscripts
    become LaTeX-friendly ^{...} / _{...} and repeating page headers/footers are skipped.
    """
    page_dict = page.get_text('dict')
    page_height = float(page_dict.get('height') or page.rect.height or 800.0)
    top_margin = page_height * 0.06
    bottom_margin = page_height * 0.93

    # Collect all span sizes to estimate normal body font size
    all_sizes = []
    for block in page_dict.get('blocks', []):
        if block.get('type') != 0:
            continue
        for line in block.get('lines', []):
            for span in line.get('spans', []):
                txt = (span.get('text') or '').strip()
                sz = span.get('size')
                if txt and sz:
                    all_sizes.append(float(sz))
    body_size = median(all_sizes) if all_sizes else 11.0

    extracted_lines: list[str] = []
    for block in page_dict.get('blocks', []):
        if block.get('type') != 0:
            continue
        for line in block.get('lines', []):
            bbox = line.get('bbox') or (0, 0, 0, 0)
            y0, y1 = float(bbox[1]), float(bbox[3])

            spans = line.get('spans', [])
            if not spans:
                continue

            # Determine baseline y of normal-sized spans on this line
            normal_origins = [
                float(s['origin'][1])
                for s in spans
                if (s.get('text') or '').strip() and float(s.get('size', body_size)) >= body_size * 0.85 and s.get('origin')
            ]
            line_baseline_y = median(normal_origins) if normal_origins else None

            parts: list[str] = []
            for span in spans:
                raw_txt = normalize_math_unicode(span.get('text') or '')
                if not raw_txt:
                    continue
                stripped = raw_txt.strip()
                sz = float(span.get('size') or body_size)
                flags = int(span.get('flags') or 0)
                origin_y = float(span['origin'][1]) if span.get('origin') else line_baseline_y

                is_small = sz <= body_size * 0.82
                is_sup_flag = bool(flags & 1)
                if stripped and len(stripped) <= 10 and line_baseline_y is not None and origin_y is not None:
                    dy = origin_y - line_baseline_y
                    if (is_sup_flag or (is_small and dy < -1.5)) and re.fullmatch(r'[A-Za-z0-9+\-]+', stripped):
                        if parts and parts[-1].endswith(' '):
                            parts[-1] = parts[-1].rstrip()
                        parts.append(f'^{{{stripped}}}' if len(stripped) > 1 else f'^{stripped}')
                        continue
                    if is_small and dy > 1.5 and re.fullmatch(r'[A-Za-z0-9+\-,]+', stripped):
                        if parts and parts[-1].endswith(' '):
                            parts[-1] = parts[-1].rstrip()
                        parts.append(f'_{{{stripped}}}' if len(stripped) > 1 else f'_{stripped}')
                        continue

                parts.append(raw_txt)

            line_text = ''.join(parts).strip()
            if not line_text:
                continue

            # Drop page edge headers/footers (page numbers, Hal X dari Y, Nama/NPM)
            if (y0 < top_margin or y1 > bottom_margin) and _PAGE_EDGE_BOILERPLATE_RE.match(line_text):
                continue

            extracted_lines.append(line_text)
        extracted_lines.append('')

    return extracted_lines


def _extract_pages_with_pymupdf(raw_bytes: bytes) -> tuple[int, list[str]]:
    import pymupdf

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
            lines = _extract_page_lines_structured(page)
            page_str = '\n'.join(lines).strip()
            if page_str:
                pages_text.append(page_str)
        return page_count, pages_text
    finally:
        doc.close()


def _extract_pages_with_pypdf(raw_bytes: bytes) -> tuple[int, list[str]]:
    from io import BytesIO
    from pypdf import PdfReader

    try:
        reader = PdfReader(BytesIO(raw_bytes))
        page_count = len(reader.pages)
    except Exception as exc:
        raise ValidationError('Could not parse PDF file. Ensure it is a valid, uncorrupted PDF.') from exc

    if page_count == 0:
        raise ValidationError('The uploaded PDF contains zero pages.')

    pages_text = []
    for page in reader.pages:
        raw_page = page.extract_text() or ''
        lines = [line.strip() for line in raw_page.splitlines() if line.strip()]
        if lines and _PAGE_EDGE_BOILERPLATE_RE.match(lines[0]):
            lines = lines[1:]
        if lines and _PAGE_EDGE_BOILERPLATE_RE.match(lines[-1]):
            lines = lines[:-1]
        page_str = '\n'.join(lines).strip()
        if page_str:
            pages_text.append(page_str)
    return page_count, pages_text


def validate_and_extract_pdf(uploaded_file) -> ExtractedPDFResult:
    """
    Strictly validate an uploaded PDF file (extension, size, magic header, PDF structure)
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
        import pymupdf  # noqa: F401
        has_pymupdf = True
    except ImportError:
        has_pymupdf = False

    if has_pymupdf:
        page_count, pages_text = _extract_pages_with_pymupdf(raw_bytes)
    else:
        try:
            import pypdf  # noqa: F401
        except ImportError as exc:
            raise ValidationError(
                'A PDF parser backend (pymupdf or pypdf) is required for PDF extraction.'
            ) from exc
        page_count, pages_text = _extract_pages_with_pypdf(raw_bytes)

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
    raw_prompt = clean_question_text(item['prompt'])
    stem, embedded_sol = split_embedded_solution(raw_prompt)
    item['prompt'] = stem
    if embedded_sol and not item.get('answer_key'):
        item['answer_key'] = embedded_sol

    opts = item.get('options') or []
    if opts and has_corrupted_options(opts):
        return

    if opts and is_essay_subquestions_not_mcq(opts):
        # Sub-questions like "a. Tentukan..." belong inside the essay prompt, not MCQ radio options
        sub_lines = [f"{o['label'].lower()}. {clean_question_text(o['text'])}" for o in opts]
        item['prompt'] = (item['prompt'] + '\n\n' + '\n'.join(sub_lines)).strip()
        item['options'] = []
        item['question_type'] = 'ESSAY'
    elif len(opts) >= 2:
        item['question_type'] = 'MCQ'

    if is_non_question_text(item['prompt']):
        return

    item['prompt'] = format_math_expressions(item['prompt'])
    if item.get('answer_key'):
        item['answer_key'] = format_math_expressions(item['answer_key'])
    for opt in item['options']:
        opt['text'] = format_math_expressions(opt['text'])

    items.append(item)
