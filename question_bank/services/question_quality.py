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
    r'catatan\s+harap\s+diperhatikan\s*:|'
    r'mahasiswa\s+(?:memahami|dapat|mampu)\b|'
    r'memahami\s+(?:dasar-dasar|terapan|konsep|definisi)\b|'
    r'menyelesaikan\s+persoalan\b|'
    r'jika\s+diberikan\s+(?:suatu\s+)?fungsi[^.]*mahasiswa\s+(?:dapat|mampu)\b|'
    r'cs[a-z]{2}\d{6}\s*[–-]|'
    r'\[[a-z]\]\s+kuis\s+\d+.*nama\s*:|'
    r'\[\d+\s*poin\]\s*pilih\s+tepat\s+satu\s+dari\s+dua\s+pilihan\s+soal|'
    r'part\s+[a-c]\b.*\bpart\s+[a-c]\b|'
    r'marks?\s+[\d.]+\s*/\s*[\d.]+|'
    r'a\.\s+[^\n]+\s+b\.\s+|'
    r'misalkan\s+[a-z]\s*=.*?(?:maka|diperoleh)\b|'
    r'substitusi\s+[a-z]\s*=|'
    r'pindahkan\s+[0-9a-zA-Z]+\s+ke\s+ruas|'
    r'sesuai\s+rumus\s+|'
    r'banyak\s+cara\s+menyusun\b|'
    r'jadi\s+solusi\b|'
    r'cara\s+\d+\b|'
    r'langkah\s+\d+\b|'
    r'lintasan\s+\d+\b|'
    r'=\s*\d'
    r')',
    re.IGNORECASE | re.DOTALL,
)

# Clipped lowercase word at start (not code/HTML/URL/option label)
_LOWERCASE_CLIPPED_START_RE = re.compile(r'^[a-z]{2,}\b')
_ALLOWED_LOWERCASE_STARTS = {
    'def', 'class', 'import', 'from', 'for', 'while', 'if', 'else', 'elif',
    'return', 'public', 'private', 'protected', 'int', 'float', 'double',
    'char', 'boolean', 'void', 'select', 'create', 'alter', 'insert', 'update',
    'delete', 'with', 'http', 'https', 'www', 'print', 'let', 'const', 'var',
    'function', 'async', 'await', 'try', 'catch', 'final', 'static',
}
_DOCSTRING_PARAM_RE = re.compile(r'^[a-z_][a-z0-9_]*:\s+(?:list|dict|int|str|float|bool|tuple|set|tabel)\b', re.I)

_TOC_LEADER_RE = re.compile(r'(?:\.\s*){6,}\d*\s*$', re.MULTILINE)
_COVER_DECLARATION_RE = re.compile(
    r'(?:PERNYATAAN\s+KESANGGUPAN|TATA\s+TERTIB\s+UJIAN)',
    re.IGNORECASE,
)
_MOODLE_ONLY_RE = re.compile(
    r'^(?:Mark\s+[\d.]+\s+out\s+of\s+[\d.]+\s*)+$',
    re.IGNORECASE,
)
_PREMIS_ONLY_RE = re.compile(
    r'(?:^Premis\s+\d+\b|\bPremis\s+\d+\s*$|\b(?:Def\.?\s*implikasi|Univ\.?\s*inst|Exist\.?\s*inst|Univ\.?\s*gen)\b)',
    re.IGNORECASE,
)
_DANGLING_IMAGE_STUB_RE = re.compile(
    r'(?:(?:graf|gambar|diagram|tabel|matriks|fungsi|persamaan|relasi)\s+(?:sebagai\s+)?berikut|diberikan\s+matriks\s*(?:\n\s*a\.|$))[.:]?\s*$',
    re.IGNORECASE,
)
_MISSING_MATRIX_BLOCK_RE = re.compile(
    r'\bdiberikan\s+matriks\s*\n+\s*a\.\s+',
    re.IGNORECASE,
)
_EMPTY_MCQ_OPTIONS_RE = re.compile(r'\nA\.\s*\n+B\.\s*\n+C\.', re.MULTILINE)

# Detect mangled 2D PDF math (flattened fractions, broken vertical bars, scrambled limits, reversed RTL math)
_MANGLED_2D_MATH_RE = re.compile(
    r'(?:'
    r'\|\|\||'
    r'\blim\s*→|'
    r'\b[23]p\s+[0-9a-zA-Z]|'
    r'\b[xyz]\s+[234]\s*[+\-−*/=y]|'
    r'\d+\s*\+\s*\d+\s+\d+\s*\+\s*\d+\s*=|'
    r'\b(?:dx|dy|dt)\s*\(\s*sec\s*\(|'
    r'!\s*0\s*\)|'
    r'\)\s*\d+\s+\d+\s*\(|'
    r'=\s*=\s*=|'
    r'[\uf020-\uf0ff]'
    r')',
)
_AMBIGUOUS_FLAT_MATRIX_RE = re.compile(
    r'(?:matriks|matrix)\s+(?:[A-Z]\s*=\s*)?((?:[-−+]?\d+(?:\s+|(?=[A-Z]\b))){5,})',
    re.IGNORECASE,
)
_MISSING_SCHEMA_STUB_RE = re.compile(
    r'Perhatikan\s+skema\s+basis\s+data\s+di\s+bawah\s+ini!\s*Berdasarkan\s+skema\s+basis\s+data\s+di\s+atas',
    re.IGNORECASE,
)
_ESSAY_OPTION_VERB_RE = re.compile(
    r'^(?:\[\d+\s*(?:poin|pts?)?\]\s*)?(?:'
    r'tentukan|hitung(?:lah)?|buktikan|jelaskan|pergunakan|gunakan|carilah|'
    r'selesaikan|gambar(?:kan)?|sketsa(?:lah)?|tunjukkan|tuliskan|buatlah|'
    r'sebutkan|lengkapi|berapakah|apakah\s+operasi|essay\s*\('
    r')\b',
    re.IGNORECASE,
)

# Detect questions whose inline math formulas/variables were lost during PDF extraction
_MISSING_MATH_HOLE_RE = re.compile(
    r'(?:'
    r'\b(?:himpunan|relasi|elemen|persamaan|fungsi|ketentuan|berikut|pada)\s+\.|'
    r'(?:^|\s),\s*,|'
    r'\bdi\s+mana\s+dan\b|'
    r'\bserta\s+dan\s+adalah\b|'
    r'\bantara\s+dan\b|'
    r'\bmemenuhi\s+nilai\s*\?|'
    r'\bNilai\s*,\s*,|'
    r'\bberdimensi\s*\(atau\s+berdimensi|'
    r'\bandaikan\s+(?:adalah|dengan)\b|'
    r'\bjika\s+(?:adalah|elemen\s+ke-)\b|'
    r'\bmaka,\s+(?:memiliki|mana)\b|'
    r'\buntuk\s*,\s*(?:mungkin|berlaku|nilai)\b|'
    r'\bdengan\s*,\s*(?:lalu|sekuens|nilai)\b|'
    r'\bterkait\s*\?|'
    r'\belem(?:en)?\s+ke-\s+dari\b|'
    r'\(Catatan:\s*\^\s*bermakna\s*\)'
    r')',
    re.IGNORECASE,
)

# Moodle Attempt Review headers, breadcrumbs (`/` or `!`), and footers
_MOODLE_STARTED_BLOCK_RE = re.compile(
    r'Started on\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday).*?'
    r'(?:Grade\s*[\d.]+\s*out\s*of\s*[\d.]+|out\s*of\s*[\d.]+(?:\s*\([\d.]+%\))?)',
    re.IGNORECASE | re.DOTALL,
)
_MOODLE_HOME_BREADCRUMB_RE = re.compile(
    r'Home\s*[/!]\s*My\s+courses\s*[/!].*?(?:[/!]\s*(?:Pre-Class\s+Quiz\s+\d+|Quiz\s+\d+[^/!\n]*|UAS\s+[^/!\n]*|UTS\s+[^/!\n]*|\[Reg\]\s+Soal[^/!\n]*)\s*|\n\n|$)',
    re.IGNORECASE | re.DOTALL,
)
_MOODLE_SHORT_BREADCRUMB_RE = re.compile(
    r'^(?:\d{2}/\d{2}/\d{2,4}\s+\d{2}[.:]\d{2}\s+\[Reg\]\s+Soal[^\n]*?Information\s+|'
    r'[/!]\s*(?:Pekan|Topic|Unit|Minggu)\s+[^/!\n]+[/!]\s*(?:Quiz|UAS|UTS)[^A-Z\n]*)',
    re.IGNORECASE,
)
_MOODLE_LEADING_PREFIX_RE = re.compile(
    r'^(?:Not\s*yet\s*answered|Notyetanswered|Not\s+answered|'
    r'Marked\s+out\s+of\s+[\d.]+|Mark\s+[\d.]+\s+out\s+of\s+[\d.]+(?:\s+Flag\s+question)?|'
    r'Flag\s+question)\s*',
    re.IGNORECASE,
)
_MOODLE_TRAILING_NOISE_RE = re.compile(
    r'(?:'
    r'\bYour\s+answer\s+is\s+(?:correct|incorrect)\.?\s*|'
    r'\bThe\s+correct\s+answers?\s+(?:is|are):.*?(?=\d{1,2}/\d{1,2}/\d{2,4}|◄|$)|'
    r'\bOne\s+possible\s+correct\s+answer\s+is:\s*[^\n]*|'
    r'◄\s*[^\n►]*Jump\s+to\.\.\.[^\n►]*►|'
    r'\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}\s*(?:AM|PM)\s+[^\n]*?Attempt\s+review(?:\s*\d+/\d+)?|'
    r'\bSelect\s+one(?:\s+or\s+more)?:\s*'
    r')',
    re.IGNORECASE | re.DOTALL,
)

# Exam header/footer boilerplate
_EXAM_RUBRIC_HEADER_RE = re.compile(
    r'^(?:\[SOLUSI\]\s*)?(?:Kuis|UTS|UAS)\s+\d*[^.\n]*?\bPetunjuk\s+Pengerjaan:\s*(?:-\s*[^\n]+\n*)*',
    re.IGNORECASE,
)
_BOILERPLATE_LINE_RE = re.compile(
    r'(?im)^(?:'
    r'nama\s*(?:/\s*npm)?\s*:\s*[_.\s]*.*$|'
    r'npm\s*:\s*[_.\s]*.*$|'
    r'kelas\s*(?:/\s*no\.?\s*bangku)?\s*:\s*[_.\s]*.*$|'
    r'(?:uas|uts|kuis)\s+[\w\s]+hal\.?\s*\d+\s+dari\s+\d+.*$|'
    r'ls\s+halaman\s+\d+\s*$|'
    r'bagian\s+[a-z]\s*:\s*[^\n]*$|'
    r'page\s+\d+\s+of\s+\d+\s*$|'
    r'fakultas\s+ilmu\s+komputer\s*$|'
    r'fasilkom\s+ui\s*$'
    r')'
)
_INLINE_EXAM_FOOTER_RE = re.compile(
    r'\s*(?:'
    r'(?:UTS|UAS|Kuis)\s+[A-Za-z0-9\s]+?\s+(?:Gasal|Genap)\s+\d{2}/\d{2}(?:\s+FASILKOM\s+UI)?|'
    r'Halaman\s+\d+\s+dari\s+\d+(?:\s+halaman)?'
    r')\.?\s*$',
    re.IGNORECASE,
)
_INLINE_NAMA_NPM_RE = re.compile(
    r'(?:UAS|UTS|Kuis)\s+[\w\s]+\s+Hal\.?\s*\d+\s+dari\s+\d+\s*Nama/NPM:.*?(?:Kelas/No\s*Bangku:[^\n]*|$)',
    re.IGNORECASE | re.DOTALL,
)
_INLINE_NAMA_NPM_UNDERSCORE_RE = re.compile(
    r'(?:Nama/NPM|Nama)\s*:\s*[_.]{3,}.*?(?:Kelas(?:/No\s*Bangku)?\s*:\s*[_.]{2,}|FASILKOM\s+UI)',
    re.IGNORECASE,
)
# PUA glyphs (E000-F8FF) + Windows tofu arrow 🡪 (U+1F86A) + ligatures
_PUA_AND_CONTROL_RE = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ue000-\uf8ff\u2008\u200b\ufeff]+')
_SOLUTION_SPLIT_RE = re.compile(
    r'(?:\n\s*|\s+)(?:SOLUSI|Solusi|Jawaban|Pembahasan)\s*:\s*(?:\n+|$)',
)

_CHAR_REPLACEMENTS = {
    '\U0001f86a': ' → ',  # 🡪 Windows Wingdings arrow
    '\ufb00': 'ff',       # ﬀ
    '\ufb01': 'fi',       # ﬁ
    '\ufb02': 'fl',       # ﬂ
    '\ufb03': 'ffi',      # ﬃ
    '\ufb04': 'ffl',      # ﬄ
    '\uff5e': '~',        # ～
}


def normalize_math_unicode(text: str) -> str:
    """
    Convert Mathematical Alphanumeric Symbols (U+1D400..U+1D7FF, e.g. 𝑓, 𝑥, 𝑠𝑖𝑛),
    PDF ligatures (ﬁ, ﬂ), and broken Windows arrow glyphs (🡪) into clean text.
    """
    out = []
    for ch in text:
        if ch in _CHAR_REPLACEMENTS:
            out.append(_CHAR_REPLACEMENTS[ch])
            continue
        code = ord(ch)
        if 0x1D400 <= code <= 0x1D7FF:
            out.append(unicodedata.normalize('NFKC', ch))
        else:
            out.append(ch)
    return ''.join(out)


def split_embedded_solution(text: str) -> tuple[str, str]:
    """
    If ``text`` contains an explicit inline 'Jawaban:' / 'Solusi:' / 'Pembahasan:' block
    after a question stem, split it into (question_prompt, solution_text).
    """
    match = _SOLUTION_SPLIT_RE.search(text)
    if not match:
        return text.strip(), ''
    stem = text[:match.start()].strip()
    sol = text[match.end():].strip()
    if len(stem) < 15:
        return text.strip(), ''
    return stem, sol


def clean_question_text(text: str) -> str:
    """Clean PDF extraction artifacts, Moodle Attempt Review wrappers, and exam header/footer noise."""
    if not text:
        return ''
    cleaned = normalize_math_unicode(text)
    cleaned = _PUA_AND_CONTROL_RE.sub(' ', cleaned)

    # Strip Moodle Attempt Review headers & breadcrumbs
    cleaned = _MOODLE_STARTED_BLOCK_RE.sub(' ', cleaned)
    cleaned = _MOODLE_HOME_BREADCRUMB_RE.sub(' ', cleaned)
    cleaned = _MOODLE_SHORT_BREADCRUMB_RE.sub('', cleaned.lstrip())
    cleaned = _MOODLE_TRAILING_NOISE_RE.sub(' ', cleaned)

    # Strip rubric headers & inline exam page footers
    cleaned = _EXAM_RUBRIC_HEADER_RE.sub('', cleaned.lstrip())
    cleaned = _INLINE_NAMA_NPM_RE.sub(' ', cleaned)
    cleaned = _INLINE_NAMA_NPM_UNDERSCORE_RE.sub(' ', cleaned)
    cleaned = _BOILERPLATE_LINE_RE.sub('', cleaned)
    cleaned = _INLINE_EXAM_FOOTER_RE.sub('', cleaned)

    for _ in range(4):
        next_cleaned = _MOODLE_LEADING_PREFIX_RE.sub('', cleaned.lstrip())
        if next_cleaned == cleaned.lstrip():
            break
        cleaned = next_cleaned

    # Normalize broken spaces around caret exponents ("3^ 3", "13 ^2" -> "3^3", "13^2")
    cleaned = re.sub(r'(\b[A-Za-z0-9)])\s+\^(\s*[A-Za-z0-9({-])', r'\1^\2', cleaned)
    cleaned = re.sub(r'(\b[A-Za-z0-9)])\^\s+([A-Za-z0-9({-])', r'\1^\2', cleaned)

    lines = [re.sub(r'[ \t]{2,}', ' ', line).rstrip() for line in cleaned.splitlines()]
    result = '\n'.join(lines)
    result = re.sub(r'\n{3,}', '\n\n', result).strip()
    return result


def _to_latex_inner(expr: str) -> str:
    """Normalize plain-text math tokens inside an equation/inequality into clean LaTeX."""
    eq = expr.strip()
    eq = eq.replace('−', '-').replace('–', '-').replace('≤', '\\le ').replace('≥', '\\ge ').replace('≠', '\\ne ')
    eq = eq.replace('π', '\\pi ').replace('∞', '\\infty ').replace('θ', '\\theta ').replace('α', '\\alpha ')
    # Convert pi fractions like "\pi 3" -> "\frac{\pi}{3}", "3\pi 4" -> "\frac{3\pi}{4}"
    eq = re.sub(r'(?<!\w)(\d*)\\pi\s+([2346])\b', lambda m: f'\\frac{{{m.group(1)}\\pi}}{{{m.group(2)}}}', eq)
    eq = re.sub(r'\b(sin|cos|tan|sec|csc|cot|ln|log)([23])\b', r'\\\1^{\2}', eq)
    eq = re.sub(r'\b(sin|cos|tan|sec|csc|cot|ln|log)\s*\(', r'\\\1(', eq)
    eq = re.sub(r'\b(sin|cos|tan|sec|csc|cot|ln|log)\b(?!\s*[({^])', r'\\\1', eq)
    eq = re.sub(r'\be\s*\^\s*(-?[A-Za-z0-9()]+)', r'e^{\1}', eq)
    eq = re.sub(r'\be(-(?:\([^)]+\)|[A-Za-z0-9]+))', r'e^{\1}', eq)
    eq = re.sub(r'\b([TP])(\d)\b', r'\1_{\2}', eq)
    eq = re.sub(r'(?<![A-Za-z_\\^])([xyzrtabcnk])([234])(?![A-Za-z0-9_])', r'\1^{\2}', eq)
    eq = re.sub(r'([A-Za-z0-9)])\^([A-Za-z0-9-]+)', r'\1^{\2}', eq)
    eq = re.sub(r'\s{2,}', ' ', eq).strip()
    return eq


def format_math_expressions(text: str) -> str:
    """
    Convert common plain-text math fragments from PDF extraction into clean KaTeX-ready
    inline LaTeX \\(...\\) without touching assembly registers ($s0, $t1), currency ($50), or code.
    """
    if not text:
        return ''

    if re.search(r'(?:<!DOCTYPE|<script|CREATE OR REPLACE|def\s+\w+\(|class\s+\w+\s*[:({]|\.include\s+")', text):
        return text

    out = normalize_math_unicode(text)

    protected: list[str] = []

    def _stash_match(m):
        protected.append(m.group(0))
        return f'@@MATH_{len(protected) - 1}@@'

    out = re.sub(
        r'```[\s\S]+?```|`[^`\n]+`|\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|(?<!\$)\$(?!\$)[^\n$]+?(?<!\$)\$(?!\$)',
        _stash_match,
        out,
    )

    # 0. Reconstruct flattened square 2x2 (4 nums) or 3x3 (9 nums) matrices:
    def _format_square_matrix(m):
        prefix = m.group(1)
        var_before = m.group(2) or ''
        nums_raw = m.group(3).replace('−', '-').split()
        var_after = m.group(4) or ''
        mat_name = var_before.strip().rstrip('=').strip() or var_after.strip() or 'A'
        n = len(nums_raw)
        if n not in (4, 9):
            return m.group(0)
        dim = 2 if n == 4 else 3
        rows = [' & '.join(nums_raw[i * dim:(i + 1) * dim]) for i in range(dim)]
        latex = f'$${mat_name} = \\begin{{bmatrix}} ' + r' \\ '.join(rows) + r' \end{bmatrix}$$'
        return f'{prefix} ' + _stash_inline(protected, latex)

    out = re.sub(
        r'\b(Diberikan\s+matriks)\s+([A-Z]\s*=\s*)?((?:[-−+]?\d+\s+){3,8}[-−+]?\d+)(?:\s+([A-Z])\b)?',
        _format_square_matrix,
        out,
    )

    # 0b. Vector transpose & bracket vectors: "bT = [3 2 1]" -> "\(b^{T} = \begin{bmatrix} 3 & 2 & 1 \end{bmatrix}\)"
    out = re.sub(
        r'\b([a-zA-Z])T\s*=\s*\[([^\]]+)\]',
        lambda m: _stash_inline(
            protected,
            f'\\({m.group(1)}^{{T}} = \\begin{{bmatrix}} '
            + ' & '.join(m.group(2).replace(',', ' ').split())
            + r' \end{bmatrix}\)',
        ),
        out,
    )
    out = re.sub(
        r'\b(?!IT\b)([A-Za-z])T\b(?=\s|[.,;)=])',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}^{{T}}\\)'),
        out,
    )
    out = re.sub(
        r'\bP-1AP\b',
        lambda m: _stash_inline(protected, r'\(P^{-1}AP\)'),
        out,
    )
    out = re.sub(
        r'\bdet\(([A-Za-z])\)',
        lambda m: _stash_inline(protected, f'\\(\\det({m.group(1)})\\)'),
        out,
    )
    out = re.sub(
        r'(?<=\bmatriks\s)([A-Z])(\d{1,2})\b',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}^{{{m.group(2)}}}\\)'),
        out,
    )

    # 0c. Calculus derivatives & limits: "d2y dx2", "dy dx", "dy dt", "lim (x,y)->(2,2)"
    out = re.sub(
        r'\bd2([yz])\s+d([xt])2\b',
        lambda m: _stash_inline(protected, f'\\(\\frac{{d^{{2}}{m.group(1)}}}{{d{m.group(2)}^{{2}}}}\\)'),
        out,
    )
    out = re.sub(
        r'\bd([yztuv])\s+d([xtuvy])\b',
        lambda m: _stash_inline(protected, f'\\(\\frac{{d{m.group(1)}}}{{d{m.group(2)}}}\\)'),
        out,
    )
    out = re.sub(
        r'\blim\s+(\([^)]+\)|[a-zA-Z])\s*→\s*(\([^)]+\)|[0-9a-zA-Z∞−-]+)',
        lambda m: _stash_inline(
            protected,
            f'\\(\\lim_{{{m.group(1)} \\to {m.group(2).replace("−", "-").replace("∞", "\\infty")}}}\\)',
        ),
        out,
    )

    # 1. Linear algebra mappings: "T: R 3 -> R 5", "T1: R2 → R2"
    out = re.sub(
        r'\b([A-Za-z])(\d?)\s*:\s*R\s*\^?\s*([2-9]|n|m)\s*(?:→|->)\s*R\s*\^?\s*([2-9]|n|m)\b',
        lambda m: _stash_inline(
            protected,
            f'\\({m.group(1)}{"_" + m.group(2) if m.group(2) else ""}: \\mathbb{{R}}^{{{m.group(3)}}} \\to \\mathbb{{R}}^{{{m.group(4)}}}\\)',
        ),
        out,
    )

    # 2. Composition / inverse / subscripted operators: "T = T1oT2", "T ≠ T2oT1", "T-1"
    out = re.sub(
        r'\b([A-Za-z])\s*([=≠])\s*([A-Za-z])(\d)\s*o\s*([A-Za-z])(\d)\b',
        lambda m: _stash_inline(
            protected,
            f'\\({m.group(1)} {"=" if m.group(2) == "=" else "\\neq"} {m.group(3)}_{{{m.group(4)}}} \\circ {m.group(5)}_{{{m.group(6)}}}\\)',
        ),
        out,
    )
    out = re.sub(
        r'\b([A-Za-z])(\d)\s*o\s*([A-Za-z])(\d)\b',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}_{{{m.group(2)}}} \\circ {m.group(3)}_{{{m.group(4)}}}\\)'),
        out,
    )
    out = re.sub(
        r'\b([A-Za-z])-1\b',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}^{{-1}}\\)'),
        out,
    )

    # 3. Congruence & mod equations: "a ≡ b(mod m)", "c ≡ 5b + 1 (mod 17)", "a mod m = b mod m"
    out = re.sub(
        r'\b([A-Za-z0-9]+)\s*≡\s*([A-Za-z0-9+\-*\s]{1,30}?)\s*\(mod\s+([A-Za-z0-9]+)\)',
        lambda m: _stash_inline(protected, f'\\({m.group(1)} \\equiv {m.group(2).strip()} \\pmod{{{m.group(3)}}}\\)'),
        out,
    )
    out = re.sub(
        r'\b([A-Za-z0-9]+)\s+mod\s+([A-Za-z0-9]+)\s*=\s*([A-Za-z0-9]+)\s+mod\s+([A-Za-z0-9]+)\b',
        lambda m: _stash_inline(protected, f'\\({m.group(1)} \\bmod {m.group(2)} = {m.group(3)} \\bmod {m.group(4)}\\)'),
        out,
    )

    # 4. PDF Computer Modern integral artifacts: "Z b a ... dx" or "R π −π ... dx"
    out = re.sub(
        r'\b[ZR]\s+([0-9a-zA-Zπ∞−-]+)\s+([0-9a-zA-Zπ∞−-]+)\s+(?=[^\n]{1,90}\bd[xytuv]\b)',
        lambda m: _stash_inline(
            protected,
            '\\(\\int_{'
            + m.group(2).replace('−', '-').replace('∞', '\\infty').replace('π', '\\pi')
            + '}^{'
            + m.group(1).replace('−', '-').replace('∞', '\\infty').replace('π', '\\pi')
            + '}\\)',
        ) + ' ',
        out,
    )

    # 5. Equations & polynomial/function definitions stopping cleanly before prose
    #    Matches "f(x) = ...", "x = cos(t)", "y = ln(...) - sin(t)", "x2 + y2 = r2", "3x + 4y + z - 12 = 0", "0 < t < π 3"
    out = re.sub(
        r'\b(?:[A-Za-z]\d?\([A-Za-z0-9,\s]+\)|[PQ]\d|[xyzr]\d?(?:\s*[+\-−]\s*[0-9xyzr]\d?)*|[0-9]+[xyz](?:\s*[+\-−]\s*[0-9]*[xyz](?:\d)?)*)\s*=\s*(?:(?![A-Z][a-z]{2,}\b|\s+(?:ketika|untuk|pada|jika|dengan|di|dan|dari|atau|adalah|maka|saat)\b|\s*\([a-e]\))[^\n.;?!]){1,70}(?=[,;\n.!?\u201d"]|\s+[A-Z][a-z]{2,}\b|\s+(?:ketika|untuk|pada|jika|dengan|di|dan|dari|atau|adalah|maka|saat)\b|\s*\([a-e]\)|$)',
        lambda m: _stash_inline(protected, f'\\({_to_latex_inner(m.group(0))}\\)'),
        out,
    )

    # 5b. Pi fractions and inequalities (including "0 < t < π 3", "π 4 ≤ θ ≤ 3π 4", "x2 + y2 ≤ 4")
    def _rep_op(op: str) -> str:
        return op.replace('<=', '\\le').replace('>=', '\\ge').replace('≤', '\\le').replace('≥', '\\ge').replace('≠', '\\ne')

    out = re.sub(
        r'\b(\d*π\s+[2346]|-?\d+|[a-zA-Zθ])\s*([<>≤≥]=?)\s*([a-zA-Zθ])\s*([<>≤≥]=?)\s*(\d*π\s+[2346]|-?\d+|[a-zA-Zθ])\b',
        lambda m: _stash_inline(
            protected,
            f'\\({_to_latex_inner(m.group(1))} {_rep_op(m.group(2))} {_to_latex_inner(m.group(3))} {_rep_op(m.group(4))} {_to_latex_inner(m.group(5))}\\)',
        ),
        out,
    )
    out = re.sub(
        r'\b([a-zA-Zθ])\s*=\s*(\d*π\s+[2346])\b',
        lambda m: _stash_inline(protected, f'\\({_to_latex_inner(m.group(1))} = {_to_latex_inner(m.group(2))}\\)'),
        out,
    )
    out = re.sub(
        r'\b(\d*)π\s+([2346])\b',
        lambda m: _stash_inline(protected, f'\\(\\frac{{{m.group(1)}\\pi}}{{{m.group(2)}}}\\)'),
        out,
    )

    # 6. Euclidean spaces R^n / R2 / R3 / Rn and matrix dimensions (4x 9, 4x4, m x n) - never touch hex 0x10
    out = re.sub(
        r'\bR\s*\^?\s*([2-9]|n|m)\b',
        lambda m: _stash_inline(protected, f'\\(\\mathbb{{R}}^{{{m.group(1)}}}\\)'),
        out,
    )
    out = re.sub(
        r'\b([1-9]\d?|[mnkp])\s*(?:×|\s+x\s*|(?<=[1-9])x\s*)(?=[1-9mnkp])\s*([1-9]\d?|[mnkp])\b',
        lambda m: _stash_inline(protected, f'\\({m.group(1)} \\times {m.group(2)}\\)'),
        out,
    )

    # 7. Subscripted math identifiers like T1, T2, P1, P2, v1, vn, x0, y0
    out = re.sub(
        r'\b([TP])([1-9])\b(?![A-Za-z0-9_])',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}_{{{m.group(2)}}}\\)'),
        out,
    )
    out = re.sub(
        r'\b([vwxyz])([0-9n])\b(?=[\s,.)\]}=<>])',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}_{{{m.group(2)}}}\\)'),
        out,
    )

    # 8. Simple linear equations like "Ax = b", "y = x", "x = 0", "rank(T) ≤ 3"
    out = re.sub(
        r'\b(rank|nullity|det)\(([A-Za-z])\)\s*([=<>≤≥≠]=?)\s*([A-Za-z0-9]+)\b',
        lambda m: _stash_inline(protected, f'\\(\\text{{{m.group(1)}}}({m.group(2)}) {_rep_op(m.group(3))} {m.group(4)}\\)'),
        out,
    )
    out = re.sub(
        r'\b([A-Za-z][A-Za-z0-9]?)\s*=\s*([A-Za-z0-9]{1,3})\b(?![=A-Za-z0-9_])',
        lambda m: _stash_inline(protected, f'\\({m.group(1)} = {m.group(2)}\\)'),
        out,
    )

    # 9. Explicit caret powers/subscripts: "3^3", "13^2", "x^2", "2^10"
    out = re.sub(
        r'(?<![A-Za-z0-9_\\^])([A-Za-z0-9)]+)\^(\{[^}]+\}|-?\d+|[a-zA-Z])(?![A-Za-z0-9_])',
        lambda m: _stash_inline(protected, f'\\({m.group(1)}^{{{m.group(2).strip("{}").replace("−", "-")}}}\\)'),
        out,
    )

    # 10. Trig powers in math: "sin2 x", "cos3 t"
    out = re.sub(
        r'\b(sin|cos|tan|sec|csc|cot)([23])\s*(?=[(\sA-Za-z])',
        lambda m: _stash_inline(protected, f'\\(\\{m.group(1)}^{{{m.group(2)}}}\\)') + ' ',
        out,
    )

    # 11. Single-variable inequalities: "m > 0", "n >= m"
    out = re.sub(
        r'\b([a-zA-Zθ])\s*([<>≤≥]=?)\s*(-?\d+|[a-zA-Zθ])\b',
        lambda m: _stash_inline(
            protected,
            f'\\({_to_latex_inner(m.group(1))} {_rep_op(m.group(2))} {_to_latex_inner(m.group(3))}\\)',
        ),
        out,
    )

    for idx, val in enumerate(protected):
        out = out.replace(f'@@MATH_{idx}@@', val)

    return out


def _stash_inline(protected: list[str], value: str) -> str:
    protected.append(value)
    return f'@@MATH_{len(protected) - 1}@@'


def is_non_question_text(text: str, *, collection_title: str = '') -> bool:
    """
    Return True if ``text`` is an exam cover page, table of contents, syllabus/CPMK item,
    formula sheet, mangled 2D PDF math/solution dump, broken missing-formula Moodle export,
    clipped mid-sentence fragment, or empty stub rather than a valid question.
    """
    if not text:
        return True
    cleaned = clean_question_text(text)
    if not cleaned:
        return True

    alpha_words = re.findall(r'[A-Za-z]+', cleaned)
    if len(alpha_words) < 2 and len(re.sub(r'\W+', '', cleaned)) < 5:
        return True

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

    if _DOCSTRING_PARAM_RE.match(cleaned):
        return True

    lw_match = _LOWERCASE_CLIPPED_START_RE.match(cleaned)
    if lw_match and lw_match.group(0).lower() not in _ALLOWED_LOWERCASE_STARTS:
        if not re.match(r'^[a-z]\.\s', cleaned):
            return True

    if len(cleaned) >= 1900 and re.search(r'[A-Za-z]{2,}$', cleaned):
        return True

    if _MOODLE_ONLY_RE.match(cleaned):
        return True

    if _MANGLED_2D_MATH_RE.search(text):
        return True

    # Reject ambiguous non-square flattened matrices (e.g., 20 numbers with unknown row/col count)
    flat_match = _AMBIGUOUS_FLAT_MATRIX_RE.search(cleaned)
    if flat_match:
        nums = flat_match.group(1).split()
        if len(nums) not in (4, 9):
            return True

    if _MISSING_SCHEMA_STUB_RE.search(cleaned):
        return True

    if _MISSING_MATH_HOLE_RE.search(cleaned):
        return True

    if _PREMIS_ONLY_RE.search(cleaned) and len(cleaned) < 120:
        return True

    if _DANGLING_IMAGE_STUB_RE.search(cleaned) and len(cleaned) < 120:
        return True

    if _MISSING_MATRIX_BLOCK_RE.search(cleaned):
        return True

    if _EMPTY_MCQ_OPTIONS_RE.search(cleaned):
        return True

    return False


def is_essay_subquestions_not_mcq(options: list) -> bool:
    """
    Return True when extracted A./B./C. items are actually essay sub-questions
    (e.g., 'a. Tentukan A^-1', 'b. Hitung det(A)') rather than multiple-choice options.
    """
    if not options:
        return False
    if len(options) > 6:
        return True

    texts = []
    labels = []
    for opt in options:
        if isinstance(opt, dict):
            labels.append((opt.get('label') or '').strip().upper())
            texts.append((opt.get('text') or '').strip())
        else:
            labels.append(str(getattr(opt, 'label', '')).strip().upper())
            texts.append(str(getattr(opt, 'text', '')).strip())

    # Duplicate labels (e.g. A, A, B, B) indicate merged solution lines rather than MCQ
    if len(labels) != len(set(labels)):
        return True

    essay_hits = sum(1 for t in texts if _ESSAY_OPTION_VERB_RE.match(t))
    return essay_hits >= 1


def has_corrupted_options(options: list) -> bool:
    """Return True if MCQ/option entries contain reversed RTL PDF math, PUA glyphs, or empty lines."""
    if not options:
        return False
    labels = []
    for opt in options:
        if isinstance(opt, dict):
            label = (opt.get('label') or '').strip().upper()
            raw_text = opt.get('text') or ''
        else:
            label = str(getattr(opt, 'label', '')).strip().upper()
            raw_text = str(getattr(opt, 'text', ''))
        labels.append(label)
        if not raw_text.strip():
            return True
        if _MANGLED_2D_MATH_RE.search(raw_text):
            return True
        if re.search(r'\bEssay\s*\(\d+\s*poin\)|\bJawab:\s*a\)', raw_text, re.I):
            return True
    if len(labels) != len(set(labels)):
        return True
    return False


def is_valid_question_text(text: str, *, collection_title: str = '', options: list | None = None) -> bool:
    if is_non_question_text(text, collection_title=collection_title):
        return False
    if options and has_corrupted_options(options):
        return False
    return True
