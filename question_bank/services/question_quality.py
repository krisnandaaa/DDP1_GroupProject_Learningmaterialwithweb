import re
import unicodedata


_NON_QUESTION_START_RE = re.compile(
    r'^(?:'
    r'nama\s*[:/]|nama\s*/\s*npm|'
    r'pengajar\s*:|'
    r'pernyataan\s+kesanggupan|'
    r'tata\s+tertib\s+ujian|'
    r'sifat\s+ujian\b|'
    r'petunjuk\s+pengerjaan|'
    r'capaian\s+pembelajaran|'
    r'identitas\s+trigonometri|'
    r'substitusi\s+trigonometri|'
    r'catatan\s*:\s*jawaban\s+benar\s+pada\s+soal|'
    r'mahasiswa\s+(?:memahami|dapat|mampu)\b|'
    r'memahami\s+(?:dasar-dasar|terapan|konsep|definisi)\b|'
    r'menyelesaikan\s+persoalan\b|'
    r'jika\s+diberikan\s+(?:suatu\s+)?fungsi[^.]*mahasiswa\s+(?:dapat|mampu)\b|'
    r'cs[a-z]{2}\d{6}\s*[–-]|'
    r'\[[a-z]\]\s+kuis\s+\d+.*nama\s*:|'
    r'part\s+[a-c]\b.*\bpart\s+[a-c]\b|'
    r'=\s*\d'
    r')',
    re.IGNORECASE | re.DOTALL,
)

_TOC_LEADER_RE = re.compile(r'(?:\.\s*){6,}\d*\s*$', re.MULTILINE)
_COVER_DECLARATION_RE = re.compile(
    r'(?:PERNYATAAN\s+KESANGGUPAN|TATA\s+TERTIB\s+UJIAN)',
    re.IGNORECASE,
)
_MOODLE_ONLY_RE = re.compile(
    r'^(?:Mark\s+[\d.]+\s+out\s+of\s+[\d.]+\s*)+$',
    re.IGNORECASE,
)
_PREMIS_ONLY_RE = re.compile(r'^Premis\s+\d+\b|\bPremis\s+\d+\s*$', re.IGNORECASE)

# Exam boilerplate lines/fragments embedded inside extracted questions
_BOILERPLATE_LINE_RE = re.compile(
    r'(?im)^(?:'
    r'nama\s*(?:/\s*npm)?\s*:\s*[_.\s]+.*$|'
    r'npm\s*:\s*[_.\s]+.*$|'
    r'kelas\s*(?:/\s*no\.?\s*bangku)?\s*:\s*[_.\s]+.*$|'
    r'(?:uas|uts|kuis)\s+[\w\s]+hal\.?\s*\d+\s+dari\s+\d+.*$|'
    r'page\s+\d+\s+of\s+\d+\s*$|'
    r'notyetanswered\s*$|'
    r'marked\s+out\s+of\s+[\d.]+\s*$|'
    r'[pv]?\s*flag\s+question\s*$|'
    r'home\s*/\s*my\s+courses\s*/.*$'
    r')'
)
_INLINE_NAMA_NPM_RE = re.compile(
    r'(?:Nama/NPM|Nama)\s*:\s*[_.]{3,}.*?(?:Kelas(?:/No\s*Bangku)?\s*:\s*[_.]{2,}|FASILKOM\s+UI)',
    re.IGNORECASE,
)
_MOODLE_HEADER_PREFIX_RE = re.compile(
    r'^(?:Not\s*yet\s*answered|Notyetanswered|Not\s+answered|Marked\s+out\s+of\s+[\d.]+|Mark\s+[\d.]+\s+out\s+of\s+[\d.]+(?:\s+Flag\s+question)?)\s*',
    re.IGNORECASE,
)
_PUA_GLYPHS_RE = re.compile(r'[\uf000-\uf8ff\u2008\u200b\ufeff]+')


def normalize_math_unicode(text: str) -> str:
    """
    Convert Mathematical Alphanumeric Symbols (U+1D400..U+1D7FF, e.g. 𝑓, 𝑥, 𝑠𝑖𝑛)
    into standard ASCII characters so formulas render cleanly without broken glyphs.
    """
    out = []
    for ch in text:
        code = ord(ch)
        if 0x1D400 <= code <= 0x1D7FF:
            out.append(unicodedata.normalize('NFKC', ch))
        else:
            out.append(ch)
    return ''.join(out)


def clean_question_text(text: str) -> str:
    """Clean PDF extraction artifacts, PUA icons, and exam header/footer noise."""
    if not text:
        return ''
    cleaned = normalize_math_unicode(text)
    cleaned = _PUA_GLYPHS_RE.sub(' ', cleaned)
    cleaned = _INLINE_NAMA_NPM_RE.sub(' ', cleaned)
    cleaned = _BOILERPLATE_LINE_RE.sub('', cleaned)
    # Strip leading Moodle score/status banners repeatedly if stacked
    for _ in range(3):
        next_cleaned = _MOODLE_HEADER_PREFIX_RE.sub('', cleaned.lstrip())
        if next_cleaned == cleaned.lstrip():
            break
        cleaned = next_cleaned
    # Collapse excessive blank lines/trailing spaces
    lines = [re.sub(r'[ \t]{2,}', ' ', line).rstrip() for line in cleaned.splitlines()]
    result = '\n'.join(lines)
    result = re.sub(r'\n{3,}', '\n\n', result).strip()
    return result


def is_non_question_text(text: str, *, collection_title: str = '') -> bool:
    """
    Return True if ``text`` is an exam cover page, table of contents, syllabus/CPMK item,
    formula sheet, or empty stub rather than an actual question.
    """
    if not text:
        return True
    cleaned = clean_question_text(text)
    if not cleaned:
        return True

    # Must contain at least two alphabetic words or >= 5 alphanumeric characters
    alpha_words = re.findall(r'[A-Za-z]+', cleaned)
    if len(alpha_words) < 2 and len(re.sub(r'\W+', '', cleaned)) < 5:
        return True

    # Reject pure number grids like "1.\n3.\n5.\n7."
    if re.fullmatch(r'[\d\s.,;:()\-_/*]+', cleaned):
        return True

    title_lower = (collection_title or '').lower()
    if 'cheatsheet' in title_lower or 'cheat sheet' in title_lower:
        return True

    if _TOC_LEADER_RE.search(cleaned):
        return True

    if _COVER_DECLARATION_RE.search(cleaned):
        return True

    if _NON_QUESTION_START_RE.match(cleaned):
        return True

    if _MOODLE_ONLY_RE.match(cleaned):
        return True

    if _PREMIS_ONLY_RE.search(cleaned) and len(cleaned) < 120:
        return True

    return False


def is_valid_question_text(text: str, *, collection_title: str = '') -> bool:
    return not is_non_question_text(text, collection_title=collection_title)
